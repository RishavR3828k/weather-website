"""
Heavy Rainfall Risk Detection: data access and risk algorithm.

Data flow:
    build_rainfall_report(city)
        -> geocode_city()            Open-Meteo geocoding API (city -> lat/lon)
        -> fetch_hourly_forecast()   Open-Meteo forecast API (hourly rain, probability, weather code)
        -> calculate_rainfall_risk() rolling 3 h / 24 h totals -> risk category + score
        -> generate_alerts() / get_recommendations()

Design rules:
    * Missing rainfall values are NEVER treated as 0. A rolling window that contains a
      missing value is invalid and is skipped.
    * Only the Python standard library is used (no requests / pandas needed).
    * Thresholds are configurable via settings.RAINFALL_RISK_THRESHOLDS.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import socket
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Iterable, Sequence

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FORECAST_HOURS = 72
USER_AGENT = "WeatherScope-RainfallRisk/1.0"

# --------------------------------------------------------------------------- #
# Configurable thresholds: (lower bound in mm, category), ascending.
# Anything below the first bound is "Low".
# 3 h  : example thresholds from the project spec.
# 24 h : IMD (India Meteorological Department) style daily classes:
#        moderate 15.6, heavy 64.5, very heavy 115.6 mm.
# --------------------------------------------------------------------------- #
DEFAULT_THRESHOLDS_3H = [(7.5, "Moderate"), (25.0, "High"), (50.0, "Extreme")]
DEFAULT_THRESHOLDS_24H = [(15.6, "Moderate"), (64.5, "High"), (115.6, "Extreme")]

RISK_SCORES = {"Unknown": 0, "Low": 1, "Moderate": 2, "High": 3, "Extreme": 4}

LOW_DATA_QUALITY_PCT = 80.0  # warn when fewer than 80% of hours have a value

THUNDERSTORM_CODES = {95, 96, 99}
HEAVY_RAIN_CODES = {65, 82}


class WeatherServiceError(Exception):
    """The upstream weather service failed (timeout, HTTP error, malformed data)."""


class LocationNotFoundError(WeatherServiceError):
    """The searched city could not be resolved to coordinates."""


# --------------------------------------------------------------------------- #
# Small numeric helpers
# --------------------------------------------------------------------------- #
def _to_number(value: Any) -> float | None:
    """Return a finite, non-negative float, or None for anything else (never 0)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not math.isfinite(value) or value < 0:
        return None
    return float(value)


def _clean(values: Iterable[Any] | None) -> list[float | None]:
    """Convert a sequence to floats, replacing missing/invalid entries with None."""
    if values is None or isinstance(values, (str, bytes, dict)):
        return []
    try:
        return [_to_number(v) for v in values]
    except TypeError:
        return []


def rolling_sums(values: Sequence[float | None], window: int) -> list[float | None]:
    """
    Rolling sum ending at each index. The entry at index i covers values[i-window+1 .. i].
    It is None when the window is incomplete or contains a missing value.
    """
    out: list[float | None] = [None] * len(values)
    if window < 1:
        return out
    for i in range(window - 1, len(values)):
        chunk = values[i - window + 1 : i + 1]
        if any(v is None for v in chunk):
            continue
        out[i] = round(sum(chunk), 3)  # type: ignore[arg-type]
    return out


def _normalise_thresholds(thresholds: Sequence[tuple[float, str]] | None, default):
    if not thresholds:
        return list(default)
    try:
        cleaned = sorted((float(b), str(c)) for b, c in thresholds)
    except (TypeError, ValueError):
        logger.warning("Invalid rainfall thresholds %r; using defaults", thresholds)
        return list(default)
    return cleaned


def classify(amount: float | None, thresholds: Sequence[tuple[float, str]]) -> str:
    """Map a rainfall amount (mm) to a category. None -> 'Unknown'."""
    if amount is None:
        return "Unknown"
    category = "Low"
    for bound, name in thresholds:
        if amount >= bound:
            category = name
    return category


def _configured_thresholds() -> tuple[list, list]:
    cfg = getattr(settings, "RAINFALL_RISK_THRESHOLDS", None) or {}
    return (
        _normalise_thresholds(cfg.get("3h"), DEFAULT_THRESHOLDS_3H),
        _normalise_thresholds(cfg.get("24h"), DEFAULT_THRESHOLDS_24H),
    )


def _confidence(max_probability: float | None) -> str:
    if max_probability is None:
        return "Unknown"
    if max_probability < 30:
        return "Low"
    if max_probability <= 60:
        return "Medium"
    return "High"


def _argmax(values: Sequence[float | None]) -> int | None:
    best_idx, best = None, None
    for i, v in enumerate(values):
        if v is not None and (best is None or v > best):
            best_idx, best = i, v
    return best_idx


# --------------------------------------------------------------------------- #
# Risk algorithm
# --------------------------------------------------------------------------- #
def calculate_rainfall_risk(
    hourly_rain: Sequence[Any] | None,
    hourly_prob: Sequence[Any] | None = None,
    times: Sequence[str] | None = None,
    thresholds_3h: Sequence[tuple[float, str]] | None = None,
    thresholds_24h: Sequence[tuple[float, str]] | None = None,
) -> dict:
    """
    Calculate heavy rainfall risk from hourly rainfall (mm).

    * Rolling 3-hour and 24-hour cumulative rainfall are computed.
    * Windows that contain a missing/invalid value are skipped (missing is NOT zero).
    * Final risk = the higher of the 3-hour and 24-hour categories.
    * Rain probability is reported separately as `confidence`; it does not change the risk.

    Never raises: empty or invalid input returns risk_category "Unknown" with a warning.
    """
    default_3h, default_24h = _configured_thresholds()
    t3 = _normalise_thresholds(thresholds_3h, default_3h)
    t24 = _normalise_thresholds(thresholds_24h, default_24h)

    rain = _clean(hourly_rain)
    probs = _clean(hourly_prob)
    # Probability is a percentage; anything above 100 is invalid.
    probs = [p if p is not None and p <= 100 else None for p in probs]
    time_list = list(times) if times is not None and not isinstance(times, str) else []

    total_hours = len(rain)
    valid_hours = sum(1 for v in rain if v is not None)
    quality = round(100.0 * valid_hours / total_hours, 1) if total_hours else 0.0

    warnings: list[str] = []
    if total_hours == 0:
        warnings.append("No hourly rainfall data was available.")
    elif valid_hours == 0:
        warnings.append("All hourly rainfall values are missing; risk cannot be assessed.")
    elif quality < LOW_DATA_QUALITY_PCT:
        warnings.append(
            f"Only {valid_hours} of {total_hours} hourly rainfall values are available "
            f"({quality:.0f}%); risk may be underestimated."
        )

    r3 = rolling_sums(rain, 3)
    r24 = rolling_sums(rain, 24)
    i3 = _argmax(r3)
    i24 = _argmax(r24)
    max_3h = r3[i3] if i3 is not None else None
    max_24h = r24[i24] if i24 is not None else None

    if valid_hours and max_3h is None:
        warnings.append(
            "No complete 3-hour window of data is available; risk cannot be assessed."
        )

    risk_3h = classify(max_3h, t3)
    risk_24h = classify(max_24h, t24)
    category = risk_3h if RISK_SCORES[risk_3h] >= RISK_SCORES[risk_24h] else risk_24h
    driver = "3h" if RISK_SCORES[risk_3h] >= RISK_SCORES[risk_24h] else "24h"

    def window(end_idx: int | None, size: int) -> dict | None:
        if end_idx is None:
            return None
        start_idx = end_idx - size + 1
        return {
            "start": time_list[start_idx] if start_idx < len(time_list) else None,
            "end": time_list[end_idx] if end_idx < len(time_list) else None,
        }

    # Confidence: highest rain probability inside the window that drives the final risk.
    max_probability = None
    if category != "Unknown":
        end_idx, size = (i3, 3) if driver == "3h" else (i24, 24)
        if end_idx is not None:
            in_window = [p for p in probs[end_idx - size + 1 : end_idx + 1] if p is not None]
            max_probability = max(in_window) if in_window else None
    overall_prob = [p for p in probs if p is not None]

    return {
        "max_3h_mm": round(max_3h, 1) if max_3h is not None else None,
        "max_3h_window": window(i3, 3),
        "max_24h_mm": round(max_24h, 1) if max_24h is not None else None,
        "max_24h_window": window(i24, 24),
        "risk_3h": risk_3h,
        "risk_24h": risk_24h,
        "risk_category": category,
        "risk_score": RISK_SCORES[category],
        "confidence": _confidence(max_probability),
        "max_probability": max_probability,
        "peak_probability": max(overall_prob) if overall_prob else None,
        "valid_hours": valid_hours,
        "total_hours": total_hours,
        "data_quality_pct": quality,
        "rolling_3h": r3,
        "warnings": warnings,
    }


# --------------------------------------------------------------------------- #
# Alerts and recommendations
# --------------------------------------------------------------------------- #
RECOMMENDATIONS = {
    "Low": [
        "No special precautions are needed; normal outdoor activities are fine.",
        "Carry an umbrella if light showers are forecast.",
        "Check the forecast again before long trips.",
    ],
    "Moderate": [
        "Carry an umbrella or raincoat and allow extra travel time.",
        "Drive carefully: roads can be slippery and visibility reduced.",
        "Keep drains and gutters around your home clear.",
        "Avoid parking under weak trees or near water-logged areas.",
        "Keep your phone charged and watch for updated forecasts.",
    ],
    "High": [
        "Avoid non-essential travel, especially through low-lying or flood-prone roads.",
        "Never drive or walk through flowing or standing floodwater.",
        "Move vehicles and valuables away from basements and ground floors.",
        "Keep emergency supplies ready: torch, power bank, drinking water, first-aid kit.",
        "Stay away from rivers, streams, drains and construction sites.",
        "Follow instructions from your local authorities.",
    ],
    "Extreme": [
        "Stay indoors and avoid all unnecessary travel.",
        "Move to higher ground or an upper floor if your area is prone to flooding.",
        "Switch off electrical mains in flooded areas and stay clear of fallen power lines.",
        "Prepare an emergency kit and keep important documents in a waterproof bag.",
        "Be ready to evacuate if instructed; know your nearest shelter.",
        "Call your local emergency number if you are in danger.",
    ],
    "Unknown": [
        "Rainfall data is unavailable or incomplete, so the risk could not be determined.",
        "Check your national or local weather service for official warnings.",
    ],
}


def get_recommendations(risk_category: str) -> list[str]:
    """Safety recommendations for a risk category."""
    return list(RECOMMENDATIONS.get(risk_category, RECOMMENDATIONS["Unknown"]))


def _fmt_time(value: str | None) -> str:
    return value.replace("T", " ") if isinstance(value, str) else "an unknown time"


def generate_alerts(
    risk: dict,
    weather_codes: Sequence[Any] | None = None,
    times: Sequence[str] | None = None,
) -> list[dict]:
    """Build weather alerts: [{level, title, message}]. Levels: info/moderate/high/extreme."""
    alerts: list[dict] = []
    category = risk.get("risk_category", "Unknown")
    window = risk.get("max_3h_window") or {}
    when = (
        f" between {_fmt_time(window.get('start'))} and {_fmt_time(window.get('end'))}"
        if window.get("start")
        else ""
    )

    if category == "Extreme":
        alerts.append({
            "level": "extreme",
            "title": "Extreme heavy rainfall risk",
            "message": f"Up to {risk['max_3h_mm']} mm in 3 hours and {risk['max_24h_mm']} mm in 24 hours "
                       f"is forecast{when}. Flooding is likely.",
        })
    elif category == "High":
        alerts.append({
            "level": "high",
            "title": "High heavy rainfall risk",
            "message": f"Heavy rain is forecast{when} (up to {risk['max_3h_mm']} mm in 3 hours). "
                       "Waterlogging is possible.",
        })
    elif category == "Moderate":
        alerts.append({
            "level": "moderate",
            "title": "Moderate rainfall expected",
            "message": f"Moderate to heavy showers are forecast{when} "
                       f"(up to {risk['max_3h_mm']} mm in 3 hours).",
        })
    elif category == "Low":
        alerts.append({
            "level": "info",
            "title": "No heavy rainfall expected",
            "message": "Forecast rainfall for the next 72 hours stays below heavy-rain thresholds.",
        })
    else:
        alerts.append({
            "level": "info",
            "title": "Risk could not be assessed",
            "message": "Rainfall data was missing or incomplete for this location.",
        })

    codes = list(weather_codes) if weather_codes is not None and not isinstance(weather_codes, str) else []
    time_list = list(times) if times is not None and not isinstance(times, str) else []

    def first_time(code_set: set[int]) -> str | None:
        for i, code in enumerate(codes):
            if isinstance(code, (int, float)) and not isinstance(code, bool) and int(code) in code_set:
                return time_list[i] if i < len(time_list) else None
        return None

    if any(isinstance(c, (int, float)) and not isinstance(c, bool) and int(c) in THUNDERSTORM_CODES for c in codes):
        alerts.append({
            "level": "high",
            "title": "Thunderstorm possible",
            "message": f"Thunderstorms are forecast starting around {_fmt_time(first_time(THUNDERSTORM_CODES))}. "
                       "Avoid open areas, tall trees and metal structures during lightning.",
        })
    if any(isinstance(c, (int, float)) and not isinstance(c, bool) and int(c) in HEAVY_RAIN_CODES for c in codes):
        alerts.append({
            "level": "moderate",
            "title": "Heavy showers in forecast",
            "message": f"Heavy rain or violent showers are forecast around {_fmt_time(first_time(HEAVY_RAIN_CODES))}.",
        })

    for text in risk.get("warnings", []):
        alerts.append({"level": "info", "title": "Data quality", "message": text})
    return alerts


# --------------------------------------------------------------------------- #
# Open-Meteo access
# --------------------------------------------------------------------------- #
def _http_get_json(url: str, params: dict) -> dict:
    full_url = f"{url}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(
        full_url, headers={"Accept": "application/json", "User-Agent": USER_AGENT}
    )
    timeout = getattr(settings, "OPEN_METEO_TIMEOUT", 10)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (fixed https URLs)
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise WeatherServiceError(f"Weather service returned an error (HTTP {exc.code}).") from exc
    except (socket.timeout, TimeoutError) as exc:
        raise WeatherServiceError("The weather service timed out. Please try again.") from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            raise WeatherServiceError("The weather service timed out. Please try again.") from exc
        raise WeatherServiceError("Could not reach the weather service. Check the connection.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise WeatherServiceError("The weather service returned an unreadable response.") from exc


def geocode_city(name: str) -> dict:
    """Resolve a city name to coordinates. Raises LocationNotFoundError if not found."""
    data = _http_get_json(
        GEOCODING_URL, {"name": name, "count": 10, "language": "en", "format": "json"}
    )
    results = data.get("results") if isinstance(data, dict) else None
    valid = []
    for item in results or []:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        lat, lon = item.get("latitude"), item.get("longitude")
        if isinstance(lat, bool) or isinstance(lon, bool):
            continue
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        valid.append(item)
    if not valid:
        raise LocationNotFoundError("City not found. Please check the spelling and try again.")
    wanted = name.casefold()
    chosen = next((r for r in valid if str(r["name"]).casefold() == wanted), valid[0])
    return {
        "name": chosen["name"],
        "admin1": chosen.get("admin1") or "",
        "country": chosen.get("country") or "",
        "latitude": float(chosen["latitude"]),
        "longitude": float(chosen["longitude"]),
        "timezone": chosen.get("timezone") or "",
    }


def fetch_hourly_forecast(lat: float, lon: float) -> dict:
    """
    Next 72 hours (from the current hour) of hourly rain, probability and weather code.
    Returns {"time": [...], "precipitation": [...], "probability": [...], "weather_code": [...]}.
    Missing measurements are kept as None.
    """
    data = _http_get_json(
        FORECAST_URL,
        {
            "latitude": lat,
            "longitude": lon,
            "hourly": "precipitation,precipitation_probability,weather_code",
            "forecast_hours": FORECAST_HOURS,
            "timezone": "auto",
        },
    )
    hourly = data.get("hourly") if isinstance(data, dict) else None
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list) or not hourly["time"]:
        raise WeatherServiceError("The weather service response did not include hourly data.")
    times = hourly["time"]

    def column(key: str) -> list:
        values = hourly.get(key)
        if not isinstance(values, list):
            return [None] * len(times)
        values = values[: len(times)]
        return values + [None] * (len(times) - len(values))

    return {
        "time": times,
        "precipitation": column("precipitation"),
        "probability": column("precipitation_probability"),
        "weather_code": column("weather_code"),
        "timezone": data.get("timezone", ""),
    }


def fetch_hourly_archive(lat: float, lon: float, day) -> dict:
    """REPLAY mode: 72 hours of archived (actual) hourly data starting at 00:00 of `day`."""
    from datetime import timedelta
    data = _http_get_json(
        "https://archive-api.open-meteo.com/v1/archive",
        {"latitude": lat, "longitude": lon, "hourly": "precipitation,weather_code",
         "start_date": day.isoformat(), "end_date": (day + timedelta(days=2)).isoformat(), "timezone": "auto"},
    )
    hourly = data.get("hourly") if isinstance(data, dict) else None
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list) or not hourly["time"]:
        raise WeatherServiceError("No archived data is available for that date.")
    n = len(hourly["time"])
    def col(k):
        v = hourly.get(k); v = v if isinstance(v, list) else []
        return (v + [None] * n)[:n]
    return {"time": hourly["time"], "precipitation": col("precipitation"),
            "probability": [None] * n, "weather_code": col("weather_code"), "timezone": data.get("timezone", "")}


# --------------------------------------------------------------------------- #
# Report builder (used by the view)
# --------------------------------------------------------------------------- #
def _cache_key(prefix: str, raw: str) -> str:
    return f"rainfall:{prefix}:{hashlib.sha1(raw.encode('utf-8')).hexdigest()}"


def _sum_valid(values: Sequence[float | None]) -> float | None:
    got = [v for v in values if v is not None]
    return round(sum(got), 1) if got else None


def build_rainfall_report(city: str, replay_date: str | None = None) -> dict:
    """Full JSON-serialisable report for a city. Raises WeatherServiceError subclasses.
    replay_date='YYYY-MM-DD' replays archived rain for that day (+48 h) instead of the live forecast."""
    ttl = getattr(settings, "RAINFALL_CACHE_SECONDS", 600)

    geo_key = _cache_key("geo", city.casefold())
    location = cache.get(geo_key)
    if location is None:
        location = geocode_city(city)
        cache.set(geo_key, location, 24 * 3600)

    report_key = _cache_key("report", f"{round(location['latitude'], 2)}:{round(location['longitude'], 2)}:{replay_date}")
    body = cache.get(report_key)
    if body is None:
        if replay_date:
            from datetime import date as _date
            forecast = fetch_hourly_archive(location["latitude"], location["longitude"], _date.fromisoformat(replay_date))
        else:
            forecast = fetch_hourly_forecast(location["latitude"], location["longitude"])
        rain = _clean(forecast["precipitation"])
        risk = calculate_rainfall_risk(
            forecast["precipitation"], forecast["probability"], forecast["time"]
        )
        warnings = list(risk["warnings"])
        first_day = rain[:24]
        if first_day and any(v is None for v in first_day):
            warnings.append("Some hourly values in the next 24 hours are missing; totals exclude them.")
        risk_for_alerts = dict(risk, warnings=risk["warnings"])
        body = {
            "summary": {
                "expected_rain_24h_mm": _sum_valid(first_day),
                "expected_rain_72h_mm": _sum_valid(rain),
                "max_3h_mm": risk["max_3h_mm"],
                "max_3h_window": risk["max_3h_window"],
                "max_24h_mm": risk["max_24h_mm"],
                "max_probability": risk["peak_probability"],
                "risk_category": risk["risk_category"],
                "risk_score": risk["risk_score"],
                "risk_3h": risk["risk_3h"],
                "risk_24h": risk["risk_24h"],
                "confidence": risk["confidence"],
                "data_quality_pct": risk["data_quality_pct"],
            },
            "hourly": {
                "time": forecast["time"],
                "precipitation": rain,
                "probability": _clean(forecast["probability"]),
                "rolling_3h": risk["rolling_3h"],
            },
            "alerts": generate_alerts(risk_for_alerts, forecast["weather_code"], forecast["time"]),
            "recommendations": get_recommendations(risk["risk_category"]),
            "warnings": warnings,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "mode": "replay" if replay_date else "live",
        }
        cache.set(report_key, body, ttl)

    return {"location": location, **body}
