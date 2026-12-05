"""Exploratory data analysis (EDA) charts for the report -> reports/figures/*.png"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand

from weather_ml.cities import CITIES
from weather_ml.data import load_city_raw, load_manifest, models_dir
from weather_ml.features import RAIN_T24_MM, add_targets, build_features, clean


class Command(BaseCommand):
    help = "Create EDA charts (monthly rain, heavy-rain events, what happens before heavy rain, feature importance)."

    def handle(self, *args, **opts):
        out = Path(settings.BASE_DIR) / "reports" / "figures"
        out.mkdir(parents=True, exist_ok=True)
        man = load_manifest()
        frames = {}
        for slug in CITIES:
            if slug in man:
                df = clean(load_city_raw(slug))
                frames[slug] = (df, add_targets(build_features(df, man[slug]["elevation"]), df))
        names = {s: CITIES[s]["name"] for s in frames}

        # 1. monthly rain
        fig, ax = plt.subplots(figsize=(9, 4.5))
        for s, (df, _) in frames.items():
            m = df["precipitation"].resample("MS").sum().groupby(lambda d: d.month).mean()
            ax.plot(m.index, m.values, marker="o", label=names[s])
        ax.set(title="Average monthly rainfall (2021-2025)", xlabel="Month", ylabel="mm", xticks=range(1, 13))
        ax.legend(fontsize=8); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(out / "01_monthly_rainfall.png", dpi=140); plt.close(fig)

        # 2. rain by hour of day
        fig, ax = plt.subplots(figsize=(9, 4.5))
        for s, (df, _) in frames.items():
            h = df["precipitation"].groupby(df.index.hour).mean()
            ax.plot(h.index, h.values, label=names[s])
        ax.set(title="Average rainfall by hour of day", xlabel="Hour", ylabel="mm / hour"); ax.legend(fontsize=8); ax.grid(alpha=.3)
        fig.tight_layout(); fig.savefig(out / "02_rain_by_hour.png", dpi=140); plt.close(fig)

        # 3. heavy-rain events per city per year
        rows = {names[s]: f.dropna(subset=["y24"]).groupby(lambda d: d.year)["y24"].sum() for s, (_, f) in frames.items()}
        ev = pd.DataFrame(rows).fillna(0)
        ax = ev.T.plot(kind="bar", figsize=(9, 4.5), width=.8)
        ax.set(title=f"Hours followed by heavy rain (>= {RAIN_T24_MM} mm in 24 h)", ylabel="hours", xlabel="")
        ax.legend(title="Year", fontsize=8); plt.xticks(rotation=0); plt.tight_layout(); plt.savefig(out / "03_heavy_rain_events.png", dpi=140); plt.close()

        # 4. what happens in the 24 h before heavy rain starts (pressure, humidity)
        fig, axes = plt.subplots(1, 2, figsize=(10, 4))
        for ax, col, label in zip(axes, ("pressure", "humidity"), ("Pressure (hPa)", "Relative humidity (%)")):
            ev_c, base_c = [], []
            for _, f in frames.values():
                f = f.dropna(subset=["y24"])
                pos = f.index[f["y24"] == 1]
                base_c.append(f[col].mean() if len(f) else np.nan)
                for t in pos[::24]:
                    seg = f[col].loc[t - pd.Timedelta(hours=24): t]
                    if len(seg) == 25:
                        ev_c.append(seg.values - seg.values[0])
            if ev_c:
                arr = np.array(ev_c); ax.plot(range(-24, 1), np.nanmean(arr, 0), lw=2)
                ax.fill_between(range(-24, 1), np.nanpercentile(arr, 25, 0), np.nanpercentile(arr, 75, 0), alpha=.25)
            ax.axhline(0, color="gray", lw=.8); ax.set(title=f"{label}: change in the 24 h before heavy rain", xlabel="hours before", ylabel="change"); ax.grid(alpha=.3)
        fig.tight_layout(); fig.savefig(out / "04_before_heavy_rain.png", dpi=140); plt.close(fig)

        # 5. feature importance
        mp = models_dir() / "metrics.json"
        if mp.exists():
            import json
            imp = json.loads(mp.read_text(encoding="utf-8"))["feature_importance"]["y24"]
            top = list(imp.items())[:12][::-1]
            fig, ax = plt.subplots(figsize=(8, 5)); ax.barh([k for k, _ in top], [v for _, v in top], color="#5579e9")
            ax.set(title="What the 24 h heavy-rain model relies on (gain %)"); fig.tight_layout(); fig.savefig(out / "05_feature_importance.png", dpi=140); plt.close(fig)
        self.stdout.write(self.style.SUCCESS(f"Saved charts to {out}"))
