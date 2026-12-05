"""Load the trained models and predict heavy-rain probability for a live location or a past date."""
from __future__ import annotations

import json
import threading
from datetime import date as date_cls, datetime, timedelta, timezone

import lightgbm as lgb
import numpy as np
import pandas as pd

from .data import http_json, models_dir
from .features import FEATURE_COLS, FEATURE_GROUPS, HOURLY_PARAM, RAIN_T6_MM, RAIN_T24_MM, build_features, clean
from .flood import assess_flood, relative_saturation

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
ARCHIVE_LAG_DAYS = 6

_lock = threading.Lock()
_cache = {"models": None, "stamp": None}


class ReplayDateError(ValueError):
    pass


def load_models():
    """Returns dict(meta, metrics, y6, y24, temp) or None if models are not trained yet."""
    d = models_dir()
    needed = [d / "meta.json", d / "metrics.json", d / "rain_y6.txt", d / "rain_y24.txt"]
    if not all(p.exists() for p in needed):
        return None
    stamp = max(p.stat().st_mtime for p in needed)
    with _lock:
        if _cache["models"] is None or _cache["stamp"] != stamp:
            temp = d / "temp_next24.txt"
            _cache["models"] = {
                "meta": json.loads((d / "meta.json").read_text(encoding="utf-8")),
                "metrics": json.loads((d / "metrics.json").read_text(encoding="utf-8")),
                "y6": lgb.Booster(model_file=str(d / "rain_y6.txt")),
                "y24": lgb.Booster(model_file=str(d / "rain_y24.txt")),
                "temp": lgb.Booster(model_file=str(temp)) if temp.exists() else None,
            }
            _cache["stamp"] = stamp
    return _cache["models"]


def parse_replay_date(value: str) -> date_cls:
    try:
        d = datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ReplayDateError("Date must look like 2025-07-08.")
    latest = date_cls.today() - timedelta(days=ARCHIVE_LAG_DAYS)
    if d > latest:
        raise ReplayDateError(f"Replay needs archived data: choose a date on or before {latest.isoformat()}.")
    if d < date_cls(1950, 1, 10):
        raise ReplayDateError("Date is too early.")
    return d


def fetch_frame(lat, lon, replay: date_cls | None = None):
    """Returns (cleaned hourly DataFrame, 'as of' timestamp, elevation)."""
    if replay is None:
        data = http_json(FORECAST_URL, {"latitude": lat, "longitude": lon, "hourly": HOURLY_PARAM,
                                        "past_days": 4, "forecast_days": 2, "timezone": "auto"}, timeout=30)
        offset = int(data.get("utc_offset_seconds", 0))
        now_local = (datetime.now(timezone.utc) + timedelta(seconds=offset)).replace(tzinfo=None)
        asof = pd.Timestamp(now_local).floor("h")
    else:
        start, end = replay - timedelta(days=4), replay + timedelta(days=1)
        data = http_json(ARCHIVE_URL, {"latitude": lat, "longitude": lon, "hourly": HOURLY_PARAM,
                                       "start_date": start.isoformat(), "end_date": end.isoformat(), "timezone": "auto"}, timeout=60)
        asof = pd.Timestamp(replay)
    h = data.get("hourly") or {}
    if not h.get("time"):
        raise RuntimeError("The weather service returned no hourly data.")
    df = pd.DataFrame({k: h.get(k, [None] * len(h["time"])) for k in HOURLY_PARAM.split(",")}, index=pd.to_datetime(h["time"]))
    return clean(df), asof, float(data.get("elevation") or 0.0)


def _group_shares(contrib: np.ndarray):
    """SHAP-style contributions (log-odds) -> grouped percentage shares, split into 'raises' and 'lowers' risk."""
    by_group = {}
    for f, c in zip(FEATURE_COLS, contrib[:-1]):
        for g, fs in FEATURE_GROUPS.items():
            if f in fs:
                by_group[g] = by_group.get(g, 0.0) + float(c)
    up = {g: v for g, v in by_group.items() if v > 0}
    down = {g: -v for g, v in by_group.items() if v < 0}
    def shares(d):
        tot = sum(d.values())
        return [{"group": g, "share_pct": round(100 * v / tot)} for g, v in sorted(d.items(), key=lambda kv: -kv[1]) if tot > 0 and v / tot >= 0.03]
    return {"raises_risk": shares(up), "lowers_risk": shares(down)}


def ml_report(lat, lon, replay: date_cls | None = None):
    models = load_models()
    if models is None:
        return {"available": False, "reason": "ML models are not trained yet. Run: python manage.py train_models"}
    df, asof, elevation = fetch_frame(lat, lon, replay)
    feats = build_features(df, elevation)
    if asof not in feats.index:
        return {"available": False, "reason": "No data for the requested time."}
    row = feats.loc[[asof]]
    missing = int(row.isna().sum(axis=1).iloc[0])
    if missing > 3:
        return {"available": False, "reason": f"{missing} model inputs are missing at {asof}; prediction skipped (missing is never treated as 0)."}
    X = row[FEATURE_COLS]
    p6 = float(models["y6"].predict(X)[0])
    p24 = float(models["y24"].predict(X)[0])
    thr6, thr24 = models["metrics"]["alert_threshold"]["y6"], models["metrics"]["alert_threshold"]["y24"]
    temp24 = float(models["temp"].predict(X)[0]) if models["temp"] else None
    r = row.iloc[0]
    snapshot = {k: (None if pd.isna(r[k]) else round(float(r[k]), 2)) for k in
                ("rain_3h", "rain_24h", "rain_72h", "humidity", "dew_point", "pressure", "dpressure_6h", "dpressure_24h",
                 "wind_speed", "cloud_cover", "soil_0_7", "temperature")}
    sat = relative_saturation(snapshot["soil_0_7"], lat, lon, models["meta"])
    future = df["precipitation"].loc[asof + pd.Timedelta(hours=1): asof + pd.Timedelta(hours=24)]
    out = {
        "available": True, "mode": "replay" if replay else "live", "asof": str(asof).replace(" ", "T")[:16],
        "prob_6h": round(p6, 4), "prob_24h": round(p24, 4),
        "threshold_6h": thr6, "threshold_24h": thr24, "alert_6h": p6 >= thr6, "alert_24h": p24 >= thr24,
        "temp_next24_c": round(temp24, 1) if temp24 is not None else None,
        "snapshot": snapshot, "saturation_pct": sat,
        "explain": {"6h": _group_shares(models["y6"].predict(X, pred_contrib=True)[0]),
                    "24h": _group_shares(models["y24"].predict(X, pred_contrib=True)[0])},
        "model_version": models["metrics"]["trained_at"],
        "targets": {"6h": f"≥ {RAIN_T6_MM:g} mm in next 6 h", "24h": f"≥ {RAIN_T24_MM:g} mm in next 24 h"},
    }
    fut6 = df["precipitation"].loc[asof + pd.Timedelta(hours=1): asof + pd.Timedelta(hours=6)]
    if replay:
        out["actual"] = {"rain_next_6h_mm": round(float(fut6.sum()), 1) if fut6.notna().all() and len(fut6) == 6 else None,
                         "rain_next_24h_mm": round(float(future.sum()), 1) if future.notna().all() and len(future) == 24 else None}
        forecast24 = None   # no archived forecast exists, so the flood indicator uses only what was known at that time
    else:
        forecast24 = round(float(future.sum()), 1) if len(future) == 24 and future.notna().all() else None
        out["forecast_rain_next_24h_mm"] = forecast24
    out["flood"] = assess_flood(sat, snapshot["rain_72h"], forecast24, p24, thr24)
    return out
