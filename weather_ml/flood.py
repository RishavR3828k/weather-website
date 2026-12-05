"""Dynamic flood-risk indicator (3 levels, as in the project slides)."""
from __future__ import annotations

import math

from .features import RAIN_T24_MM

MODERATE_24H_MM = 15.6     # IMD "moderate" daily rain
EXTREME_24H_MM = 115.6     # IMD "very heavy" daily rain
LEVELS = {1: "Low risk", 2: "Moderate risk", 3: "Critical flood warning"}
DESCRIPTIONS = {
    1: "Normal drainage capacity. Soil is not saturated and no heavy rain is expected.",
    2: "Localised pooling possible. Ground is wet and/or significant rain is expected.",
    3: "Wet ground plus heavy rain: overflow of drains and low-lying areas is likely.",
}


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def relative_saturation(soil, lat, lon, meta):
    """
    Soil moisture (m3/m3) -> 0-100 % 'relative saturation' for that region
    (spatial normalisation: 5th percentile = 0 %, 95th percentile = 100 %, using the nearest trained city).
    """
    if soil is None or soil != soil:
        return None
    stats = meta.get("soil_stats", {}).get("_global", {"p5": 0.1, "p95": 0.4})
    best = None
    for slug, (clat, clon) in meta.get("coords", {}).items():
        d = haversine_km(lat, lon, clat, clon)
        if d <= 600 and (best is None or d < best[0]) and slug in meta.get("soil_stats", {}):
            best = (d, slug)
    if best:
        stats = meta["soil_stats"][best[1]]
    lo, hi = stats["p5"], stats["p95"]
    return round(max(0.0, min(100.0, (soil - lo) / max(hi - lo, 1e-6) * 100)), 1)


def assess_flood(saturation_pct, past_72h_mm, forecast_24h_mm, prob_24h, alert_thr_24h):
    """Return level 1-3 with the reasons that triggered it. Any input may be None (unknown)."""
    reasons = []
    sat = saturation_pct
    heavy_expected = (prob_24h is not None and alert_thr_24h is not None and prob_24h >= alert_thr_24h) or \
                     (forecast_24h_mm is not None and forecast_24h_mm >= RAIN_T24_MM)
    wet = sat is not None and sat >= 75
    damp = sat is not None and sat >= 40

    if sat is not None:
        reasons.append(f"Soil saturation is {sat:.0f}% of its usual range for this region.")
    if past_72h_mm is not None:
        reasons.append(f"{past_72h_mm:.0f} mm of rain fell in the last 72 hours.")
    if forecast_24h_mm is not None:
        reasons.append(f"{forecast_24h_mm:.0f} mm of rain is forecast for the next 24 hours.")
    if prob_24h is not None:
        reasons.append(f"The ML model gives {prob_24h * 100:.0f}% probability of heavy rain (>= {RAIN_T24_MM} mm) in 24 h.")

    fc, past = (forecast_24h_mm or 0), (past_72h_mm or 0)
    level = 1
    if fc >= EXTREME_24H_MM or (wet and heavy_expected) or (wet and past >= 100):
        level = 3
    elif heavy_expected or (damp and (fc >= MODERATE_24H_MM or past >= RAIN_T24_MM)) or (wet and (fc >= 5 or past >= MODERATE_24H_MM)):
        level = 2          # wet ground ALONE (no rain around) is not flagged: nothing is going to flood
    if wet and level == 1:
        reasons.append("Ground is wet but little rain is expected, so flooding is unlikely.")
    if sat is None and prob_24h is None and forecast_24h_mm is None:
        reasons.append("Not enough data to judge flood risk.")
    return {"level": level, "label": LEVELS[level], "description": DESCRIPTIONS[level],
            "saturation_pct": sat, "reasons": reasons}
