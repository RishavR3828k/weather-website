"""Local dataset helpers: HTTP with retries, and reading the saved parquet files."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd
from django.conf import settings

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
USER_AGENT = "WeatherScope-DataScience/1.0"


def raw_dir() -> Path:
    return Path(settings.BASE_DIR) / "data" / "raw"


def models_dir() -> Path:
    return Path(settings.BASE_DIR) / "models"


def http_json(url: str, params: dict, timeout: int = 120, retries: int = 4) -> dict:
    full = f"{url}?{urllib.parse.urlencode(params)}"
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(full, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                time.sleep(20 * (attempt + 1))   # rate limited: wait and retry
            elif e.code >= 500:
                time.sleep(5 * (attempt + 1))
            else:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Request failed after {retries} tries: {last}")


def load_manifest() -> dict:
    p = raw_dir() / "manifest.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def load_city_raw(slug: str) -> pd.DataFrame:
    return pd.read_parquet(raw_dir() / f"{slug}.parquet")
