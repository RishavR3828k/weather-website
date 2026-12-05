# WeatherScope – Fixed City Search & Compare

## Setup (Django + pipenv)

The site is served by Django (needed for the Heavy Rainfall Risk Detection API and the ML features).

**Prerequisites:** Python 3.13 and an internet connection (weather data comes from Open-Meteo; charts load Chart.js from a CDN).

```bash
# 1. Get the code (run everything below from the folder that contains manage.py)
git clone <repo-url>
cd <repo-folder>

# 2. Install pipenv (once per machine)
pip install --user pipenv

# 3. Create the virtualenv and install packages from Pipfile.lock
pipenv install

# 4. Create Django's built-in tables (makes db.sqlite3)
pipenv run python manage.py migrate

# 5. Start the server
pipenv run python manage.py runserver
```

Open http://127.0.0.1:8000/. Each sidebar tab has its own URL (for example `/forecast/`, `/riskmap/`), so reloading keeps you on the same tab.

The trained models (`models/`) and the downloaded weather data (`data/raw/`) are committed, so no download or training is needed to run.

### Optional
- **Shell:** run `pipenv shell` once, then use plain `python manage.py ...` without the `pipenv run` prefix.
- **AI assistant:** copy `.env.example` to `.env` (`copy .env.example .env` on Windows) and set `GEMINI_API_KEY=...`. It is loaded automatically; without a key everything else still works. Keep `.env` out of git.
- **Tests:** `pipenv run python manage.py test`
- **Dev tools:** `pipenv install --dev` adds matplotlib and jupyter (only needed for `make_figures` and notebooks).
- **Without pipenv:** `pip install -r requirements.txt`, then the same `manage.py` commands.

### Troubleshooting
- `pipenv` not found on Windows: use `python -m pipenv install` and `python -m pipenv run python manage.py runserver`.
- Wrong Python version: the Pipfile pins 3.13. Install it, or run `pipenv --python 3.13 install`.
- `ModuleNotFoundError: pandas`: you ran `python manage.py ...` outside the virtualenv. Use `pipenv run` or `pipenv shell`.
- Blank forecast or charts: the app needs internet for Open-Meteo and the Chart.js CDN.

Live Server / `python -m http.server` do not work: the app needs the Django endpoints.

## ML features (heavy-rain model, flood risk, risk map, assistant)
The trained models and results are already in `models/` and `reports/`. To rebuild from scratch:
```
pipenv run python manage.py download_weather   # 5 years of hourly data, 7 cities -> data/raw/ (~2 min, needs internet)
pipenv run python manage.py train_models       # trains + evaluates -> models/, reports/RESULTS.md (~2 min)
pipenv run python manage.py make_figures       # EDA charts -> reports/figures/
pipenv run python manage.py test               # 49 tests
```
Sidebar pages: **Heavy rainfall risk** (rules + ML + flood + replay + assistant), **Risk map**, **Model performance**.
Optional: put `GEMINI_API_KEY=...` in `.env` (free key: https://aistudio.google.com/apikey) so the assistant uses Gemini; without it a built-in answer is used.
Notes for the viva: `reports/VIVA_NOTES.md`.

## Heavy Rainfall Risk Detection
- Sidebar -> **Heavy rainfall risk**. Search a city; Django geocodes it, fetches the next 72 hours of hourly rain from Open-Meteo, and returns JSON.
- API: `GET /rainfall-risk/api/?city=Mumbai` (400 missing city, 404 unknown city, 502 weather service failure).
- Algorithm: `rainfall_detection/services.py -> calculate_rainfall_risk()`. Rolling 3-hour totals (Low <7.5, Moderate 7.5-24.9, High 25-49.9, Extreme >=50 mm) plus a rolling 24-hour check (IMD-style 15.6 / 64.5 / 115.6 mm). The higher category wins. Rain probability is shown separately as confidence. Missing values are never treated as 0: a window containing one is skipped.
- Tune thresholds without editing code: set `RAINFALL_RISK_THRESHOLDS` in `weatherscope/settings.py` (example is commented there).
- Tests: `python manage.py test rainfall_detection`
- Results are cached for 10 minutes per location. This is an indicator, not an official warning.

## Troubleshooting
- `ModuleNotFoundError: rainfall_detection` - the folder needs `__init__.py`; run commands from the folder containing `manage.py`.
- Page unstyled / 404 on `/static/...` - run via `manage.py runserver` with `DJANGO_DEBUG` unset or `1`; files live in `static/`.
- "Could not reach the server" in the rainfall page - Django is not running, or the page was opened as a file / through another server.
- 502 "weather service timed out" - Open-Meteo unreachable; check the internet connection and retry.
- `TemplateDoesNotExist: index.html` - `index.html` must be in `templates/`.

## Fixes in this build
- City search validates the geocoding response and coordinates before changing the dashboard location.
- Searches up to 10 matching place results and prefers an exact city-name match.
- City-search requests time out cleanly and display a useful error when a city cannot be found.
- Missing/null weather values now display as `—` instead of misleading `0`, `null`, or `NaN` values.
- Current weather and forecast cards handle partial API responses safely.
- Two-city and multi-city comparison reject responses with no usable current readings.
- Existing two-city and multi-city comparison features and startup fixes are retained.

## Data note
Live values require the Open-Meteo service to be reachable. Historical charts may show clearly labelled demo data if the archive API is unavailable; that demo data is not live weather.
