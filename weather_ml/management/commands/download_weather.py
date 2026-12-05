import json
from datetime import datetime, timezone

import pandas as pd
from django.core.management.base import BaseCommand

from weather_ml.cities import CITIES, END_DATE, START_DATE, TIMEZONE
from weather_ml.data import ARCHIVE_URL, http_json, load_manifest, raw_dir
from weather_ml.features import HOURLY_PARAM, WEATHER_VARS


class Command(BaseCommand):
    help = "Download 5 years of hourly weather for each city into data/raw/ (re-run safely: skips finished cities)."

    def add_arguments(self, parser):
        parser.add_argument("--summary", action="store_true", help="Only print a summary of the downloaded data.")
        parser.add_argument("--force", action="store_true", help="Download again even if the file exists.")

    def handle(self, *args, **opts):
        raw_dir().mkdir(parents=True, exist_ok=True)
        manifest = load_manifest()
        if not opts["summary"]:
            for slug, c in CITIES.items():
                path = raw_dir() / f"{slug}.parquet"
                if path.exists() and slug in manifest and not opts["force"]:
                    self.stdout.write(f"[skip] {c['name']} already downloaded")
                    continue
                self.stdout.write(f"[download] {c['name']} {START_DATE} -> {END_DATE} ...")
                data = http_json(ARCHIVE_URL, {
                    "latitude": c["lat"], "longitude": c["lon"], "start_date": START_DATE,
                    "end_date": END_DATE, "hourly": HOURLY_PARAM, "timezone": TIMEZONE,
                })
                h = data["hourly"]
                df = pd.DataFrame({k: h[k] for k in WEATHER_VARS}, index=pd.to_datetime(h["time"]))
                df.index.name = "time"
                df.to_parquet(path)
                manifest[slug] = {
                    "name": c["name"], "lat": data.get("latitude", c["lat"]), "lon": data.get("longitude", c["lon"]),
                    "elevation": data.get("elevation"), "rows": int(len(df)),
                    "start": str(df.index.min()), "end": str(df.index.max()),
                    "missing": {k: int(df[k].isna().sum()) for k in WEATHER_VARS},
                    "downloaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "source": "Open-Meteo archive (ERA5 reanalysis)",
                }
                (raw_dir() / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
                self.stdout.write(self.style.SUCCESS(f"    saved {len(df):,} rows, elevation {data.get('elevation')} m"))
        manifest = load_manifest()
        if not manifest:
            self.stdout.write(self.style.ERROR("Nothing downloaded yet. Run without --summary."))
            return
        self.stdout.write("\nCity        Rows     Start                End                  Missing values")
        for slug, m in manifest.items():
            self.stdout.write(f"{m['name']:<11} {m['rows']:<8,} {m['start'][:16]:<20} {m['end'][:16]:<20} {sum(m['missing'].values())}")
