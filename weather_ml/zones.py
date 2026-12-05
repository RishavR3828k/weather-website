"""Location-wise risk map: a 3x3 grid of zones around the searched city, scored 0-10."""
from __future__ import annotations

import math

from .data import http_json
from .flood import relative_saturation

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
STEP_DEG = 0.08   # about 9 km between zone centres

# Adjustable weights (sum to 1). Water collects in low, flat, wet places that receive a lot of rain.
ZONE_WEIGHTS = {"rain": 0.45, "saturation": 0.25, "low_elevation": 0.20, "flatness": 0.10}
NAMES = [["North-West", "North", "North-East"], ["West", "Center", "East"], ["South-West", "South", "South-East"]]


def level_for(score):
    return ("Low", "#2fa86b") if score < 3.5 else ("Medium", "#e6b800") if score < 6.5 else ("High", "#d64541")


def grid_points(lat, lon):
    pts = []
    for r, dy in enumerate((1, 0, -1)):
        for c, dx in enumerate((-1, 0, 1)):
            pts.append({"row": r, "col": c, "name": NAMES[r][c],
                        "lat": round(lat + dy * STEP_DEG, 5), "lon": round(lon + dx * STEP_DEG / max(math.cos(math.radians(lat)), 0.2), 5)})
    return pts


def _slope_pct(pts, elev, i):
    p = pts[i]
    best = 0.0
    for j, q in enumerate(pts):
        if j == i or abs(q["row"] - p["row"]) > 1 or abs(q["col"] - p["col"]) > 1:
            continue
        dy = (q["lat"] - p["lat"]) * 111_000
        dx = (q["lon"] - p["lon"]) * 111_000 * math.cos(math.radians(p["lat"]))
        best = max(best, abs(elev[j] - elev[i]) / max(math.hypot(dx, dy), 1) * 100)
    return best


def compute_zones(lat, lon, meta, replay=None):
    """replay: a datetime.date -> use archived actual rain of that calendar day instead of the live 24 h forecast."""
    pts = grid_points(lat, lon)
    params = {"latitude": ",".join(str(p["lat"]) for p in pts), "longitude": ",".join(str(p["lon"]) for p in pts),
              "hourly": "precipitation,soil_moisture_0_to_7cm", "timezone": "auto"}
    if replay:
        data = http_json(ARCHIVE_URL, {**params, "start_date": replay.isoformat(), "end_date": replay.isoformat()})
    else:
        data = http_json(FORECAST_URL, {**params, "forecast_hours": 24})
    results = data if isinstance(data, list) else [data]
    if len(results) != len(pts):
        raise RuntimeError("Unexpected response from the weather service for the zone grid.")
    elev = [float(r.get("elevation") or 0) for r in results]
    lo, hi = min(elev), max(elev)
    zones = []
    for i, (p, r) in enumerate(zip(pts, results)):
        h = r.get("hourly", {})
        rain_vals = [v for v in h.get("precipitation", []) if isinstance(v, (int, float))]
        rain24 = round(sum(rain_vals), 1) if rain_vals else None
        soil = next((v for v in h.get("soil_moisture_0_to_7cm", []) if isinstance(v, (int, float))), None)
        sat = relative_saturation(soil, p["lat"], p["lon"], meta)
        slope = _slope_pct(pts, elev, i)
        lowness = 0.5 if hi - lo < 10 else (hi - elev[i]) / (hi - lo)
        comp = {
            "rain": min((rain24 or 0) / 115.6, 1.0),
            "saturation": (sat or 0) / 100,
            "low_elevation": lowness,
            "flatness": 1 - min(slope / 5.0, 1.0),
        }
        score = round(10 * sum(ZONE_WEIGHTS[k] * comp[k] for k in ZONE_WEIGHTS), 1)
        level, color = level_for(score)
        zones.append({"name": p["name"], "lat": p["lat"], "lon": p["lon"], "elevation_m": round(elev[i]),
                      "slope_pct": round(slope, 1), "rain_24h_mm": rain24, "saturation_pct": sat,
                      "score": score, "level": level, "color": color})
    return {"center": {"lat": lat, "lon": lon}, "weights": ZONE_WEIGHTS, "zones": zones,
            "mode": "replay" if replay else "live", "date": replay.isoformat() if replay else None}
