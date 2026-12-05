"""
Feature engineering: ONE place used by both training and the live website,
so the model sees identical inputs in both (avoids "training/serving skew").

Rules:
  * Every feature looks BACKWARD only (past + current hour). Targets look FORWARD.
  * Missing rainfall is never treated as 0: a rolling window with a gap becomes NaN.
  * Gaps of up to 3 hours in non-rain inputs are filled by time interpolation.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WEATHER_VARS = [
    "precipitation", "relative_humidity_2m", "dew_point_2m", "pressure_msl", "cloud_cover",
    "wind_speed_10m", "wind_direction_10m", "temperature_2m",
    "soil_moisture_0_to_7cm", "soil_moisture_7_to_28cm",
]
HOURLY_PARAM = ",".join(WEATHER_VARS)

RAIN_T6_MM = 25.0     # target 1: >= 25 mm in the next 6 hours  (IMD "heavy" rate)
RAIN_T24_MM = 64.5    # target 2: >= 64.5 mm in the next 24 hours (IMD "heavy rain")

FEATURE_COLS = [
    "rain_1h", "rain_3h", "rain_6h", "rain_24h", "rain_72h",
    "pressure", "dpressure_3h", "dpressure_6h", "dpressure_24h",
    "humidity", "dhumidity_6h", "dew_point", "ddew_6h", "dew_depression",
    "temperature", "dtemp_24h", "cloud_cover",
    "wind_speed", "wind_u", "wind_v",
    "soil_0_7", "soil_7_28",
    "month_sin", "month_cos", "hour_sin", "hour_cos", "elevation",
]

# Human-readable groups used when explaining predictions (SHAP-style attribution).
FEATURE_GROUPS = {
    "Recent rainfall": ["rain_1h", "rain_3h", "rain_6h", "rain_24h", "rain_72h"],
    "Pressure trend": ["pressure", "dpressure_3h", "dpressure_6h", "dpressure_24h"],
    "Humidity / moisture in air": ["humidity", "dhumidity_6h", "dew_point", "ddew_6h", "dew_depression"],
    "Wind": ["wind_speed", "wind_u", "wind_v"],
    "Soil wetness": ["soil_0_7", "soil_7_28"],
    "Cloud cover": ["cloud_cover"],
    "Temperature": ["temperature", "dtemp_24h"],
    "Season / time of day": ["month_sin", "month_cos", "hour_sin", "hour_cos"],
    "Location (elevation)": ["elevation"],
}
FEATURE_TO_GROUP = {f: g for g, fs in FEATURE_GROUPS.items() for f in fs}

_CLIP = {
    "relative_humidity_2m": (0, 100), "cloud_cover": (0, 100), "wind_speed_10m": (0, 400),
    "wind_direction_10m": (0, 360), "pressure_msl": (850, 1090), "temperature_2m": (-60, 60),
    "dew_point_2m": (-80, 50), "soil_moisture_0_to_7cm": (0, 1), "soil_moisture_7_to_28cm": (0, 1),
}


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Hourly regular index, impossible values -> NaN, short gaps interpolated (not rain)."""
    out = df.copy()
    out.index = pd.to_datetime(out.index)
    out = out[~out.index.duplicated()].sort_index().asfreq("h")
    for col in WEATHER_VARS:
        if col not in out:
            out[col] = np.nan
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out.loc[out["precipitation"] < 0, "precipitation"] = np.nan
    for col, (lo, hi) in _CLIP.items():
        out.loc[(out[col] < lo) | (out[col] > hi), col] = np.nan
    other = [c for c in WEATHER_VARS if c != "precipitation"]
    out[other] = out[other].interpolate(method="time", limit=3, limit_area="inside")
    return out[WEATHER_VARS]


def build_features(df: pd.DataFrame, elevation: float) -> pd.DataFrame:
    """df must already be clean(). Returns FEATURE_COLS indexed like df."""
    p = df["precipitation"]
    f = pd.DataFrame(index=df.index)
    for h in (1, 3, 6, 24, 72):
        f[f"rain_{h}h"] = p.rolling(h, min_periods=h).sum()   # NaN if any hour missing
    pr = df["pressure_msl"]
    f["pressure"] = pr
    for h in (3, 6, 24):
        f[f"dpressure_{h}h"] = pr - pr.shift(h)
    f["humidity"] = df["relative_humidity_2m"]
    f["dhumidity_6h"] = f["humidity"] - f["humidity"].shift(6)
    f["dew_point"] = df["dew_point_2m"]
    f["ddew_6h"] = f["dew_point"] - f["dew_point"].shift(6)
    f["dew_depression"] = df["temperature_2m"] - df["dew_point_2m"]
    f["temperature"] = df["temperature_2m"]
    f["dtemp_24h"] = f["temperature"] - f["temperature"].shift(24)
    f["cloud_cover"] = df["cloud_cover"]
    rad = np.deg2rad(df["wind_direction_10m"])
    f["wind_speed"] = df["wind_speed_10m"]
    f["wind_u"] = -df["wind_speed_10m"] * np.sin(rad)   # east-west component
    f["wind_v"] = -df["wind_speed_10m"] * np.cos(rad)   # north-south component
    f["soil_0_7"] = df["soil_moisture_0_to_7cm"]
    f["soil_7_28"] = df["soil_moisture_7_to_28cm"]
    m = df.index.month.values
    hr = df.index.hour.values
    f["month_sin"], f["month_cos"] = np.sin(2 * np.pi * m / 12), np.cos(2 * np.pi * m / 12)
    f["hour_sin"], f["hour_cos"] = np.sin(2 * np.pi * hr / 24), np.cos(2 * np.pi * hr / 24)
    f["elevation"] = float(elevation)
    return f[FEATURE_COLS]


def add_targets(f: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """Add forward-looking targets (what happens AFTER hour t)."""
    p = df["precipitation"]
    out = f.copy()
    for n, name in ((6, "fut_rain_6h"), (24, "fut_rain_24h")):
        fwd = p.iloc[::-1].rolling(n, min_periods=n).sum().iloc[::-1]   # sum of t .. t+n-1
        out[name] = fwd.shift(-1)                                       # sum of t+1 .. t+n
    out["y6"] = np.where(out["fut_rain_6h"].isna(), np.nan, (out["fut_rain_6h"] >= RAIN_T6_MM).astype(float))
    out["y24"] = np.where(out["fut_rain_24h"].isna(), np.nan, (out["fut_rain_24h"] >= RAIN_T24_MM).astype(float))
    out["temp_next24"] = df["temperature_2m"].shift(-24)
    return out
