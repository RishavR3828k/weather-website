# WeatherScope: Project Roadmap (Data Science + ML)

> **STATUS (5 Dec 2026): Phases 1–8 are BUILT** in the compressed 1-day form. See the table at the end of this file for what was done vs cut. Run instructions: README.md. Presentation material: `reports/VIVA_NOTES.md`, `reports/RESULTS.md`, `reports/figures/`.

**Goal:** turn WeatherScope into a real data science capstone that delivers the 5 core features in
*"data analysis and weather prediction.pdf"*, built on **local data** and **models we train ourselves**.

**How we split the work:**
- **Claude** writes all code, notebooks, scripts, tests and explanations.
- **You** run commands, look at results, tick the checklists, make the few decisions, and learn
  enough to present and answer questions.

Every phase has these sections:

| Section | Meaning |
|---|---|
| 🎯 Goal | What the phase achieves, in plain English |
| 🤖 Claude does | Files and code Claude writes |
| 🧑 You do | Exact steps for you, in order |
| ✅ Check | How to know it worked. Don't move on until every box is ticked |
| 🎓 Learn | The concepts examiners may ask about, in simple words |

> **Rule for working with Claude:** start each phase by saying *"Start Phase N of ROADMAP.md"*.
> When it's done, go through the ✅ checklist yourself and tell Claude anything that failed
> (copy-paste the error text).

---

## 0. Read this first: problems in the PDF

The PDF is a pitch deck. Some of its claims can't be kept as they are, and examiners **will** notice:

| PDF says | Problem | What we do instead |
|---|---|---|
| "94.2% precision", and the model table (RMSE 2.41 / 1.12 / 0.85 °C, accuracy 76.5% / 91.4% / 94.2%) | **Made-up numbers.** Presenting results you didn't measure is academic misconduct. | Our code measures real numbers and the website shows them. We put those numbers in the deck. They will be lower, and that's fine. |
| Alert when rain exceeds **50 mm/h** | Checked: in 10 years of hourly Mumbai data, the wettest hour was **47.6 mm**. A 50 mm/h alert would never fire, and a model can't learn from zero examples. | Use the **3-hour** and **24-hour** thresholds already in the app (25 mm in 3 h = High, 64.5 mm in 24 h = IMD "heavy"). The data has hundreds of these cases. |
| "Accuracy" for rainfall | Heavy rain is rare (about 1% of hours). A model that always says "no rain" scores 99% accuracy and is useless. | Report **precision, recall, F1, PR-AUC** (explained in Phase 3). |
| "Storm cell trajectory estimation" | Tracking storm cells needs radar images, which we don't have. | Reword to **"6-hour and 24-hour ahead heavy-rain probability"**. |
| "Real-time sensor streams" | We have no sensors. | "Live weather API data + 10 years of historical archive data". Sensors stay under "Future Scope", as on slide 9. |
| Stack: Streamlit / Flask, GeoPandas, Folium | We built on **Django**. Leaflet.js alone is enough for the map. | Update the stack slide: Django, Pandas, Scikit-learn, LightGBM, SHAP, Leaflet.js, Chart.js. |
| "Soil saturation 40% / 75%" | Real soil saturation needs field sensors. | We use **soil moisture from the archive**, scaled to 0–100% *for each location* ("relative saturation"). The 40% / 75% levels then work. |

**Data facts (checked 5 Dec 2026, Mumbai, 2015–2024):**
- 87,672 hourly rows, 10 weather variables, 0 missing values, about 22 seconds to download.
- Available: rain, humidity, dew point, sea-level pressure, cloud cover, wind speed and direction,
  temperature, soil moisture (0–7 cm and 7–28 cm).
- Not available: CAPE (storm energy), which came back empty. We leave it out.

---

## Decisions (made on 5 Dec 2026)

| # | Decision | Answer |
|---|---|---|
| D1 | Cities | **Dehradun** (main) + Delhi, Mumbai, Chennai, Kolkata, Guwahati, Bengaluru |
| D2 | Years | **5 years**: 2021-01-01 → 2025-12-31 (train 2021–2023, validate 2024, test 2025) |
| D3 | Chatbot | **Google Gemini API**. Your key goes in `.env` as `GEMINI_API_KEY`. If the key is missing or Gemini fails, the assistant falls back to built-in answers |
| D4 | LSTM | **Skipped.** Phase 10 is dropped. The comparison is Linear/Logistic Regression vs Random Forest vs LightGBM |
| D5 | Deadline | **1 day**, so the plan below is compressed |

## ⏱️ 1-day plan (what actually gets done)

Claude builds Phases 1–8 in one go, in compact form. Your work is only these steps:

| When | You do | Time |
|---|---|---|
| Now | Get a Gemini API key (steps in Phase 8) and paste it into `.env` | 5 min |
| After Claude reports "data + models ready" | Run the site and click through the checklist Claude gives you | 20 min |
| Then | Read `reports/VIVA_NOTES.md` and `reports/RESULTS.md`, and update your slides with the **real** numbers | 1–2 h |
| Before submitting | Rehearse the demo script twice | 30 min |

What's cut to fit the day:
- No separate notebooks for every phase. There is **one** EDA notebook, plus scripts that save charts.
- The risk map uses a simple 3×3 zone grid.
- No SHAP library: LightGBM computes the same SHAP values itself, so there's one heavy package less.

---

## Overview of phases

```
Phase 0  Setup & safety net (git)                 ← you mostly
Phase 1  Download local dataset                   → data/raw/*.parquet
Phase 2  Clean + explore data (EDA notebook)      → charts for your report
Phase 3  Heavy-rain ML model          (Feature 01)
Phase 4  Model comparison + temp model (Feature 05)
Phase 5  Put the ML model into the website + "historical replay" demo mode
Phase 6  Flood-risk indicator         (Feature 02)
Phase 7  Location-wise risk map       (Feature 03)
Phase 8  Explainable AI assistant     (Feature 04)
Phase 9  Testing, report, slides, viva prep
Phase 10 (optional) LSTM neural network
```

The phases depend on each other in this order. Don't skip ahead:
`0 → 1 → 2 → 3 → (4 and 5) → 6 → 7 → 8 → 9`

### Planned project structure
```
weather1/
  weatherscope/            Django settings (exists)
  rainfall_detection/      rule-based risk feature (exists)
  weather_ml/              NEW Django app: everything ML
    features.py            ONE place that turns weather data into model inputs
                           (used by both training and the live website, so they never disagree)
    management/commands/   download_weather, build_dataset, train_models (run with manage.py)
    predict.py             loads trained models and predicts for live data
    flood.py, zones.py, assistant.py
  notebooks/               01_eda, 02_rain_model, 03_model_comparison (Jupyter)
  data/raw/  data/processed/   local dataset (NOT committed to git, re-downloadable)
  models/                  trained model files + metrics.json (committed, small)
  reports/figures/         PNG charts for your report and slides
```

---

## Phase 0: Setup and safety net

🎯 **Goal:** save the current working version in git, so nothing can be lost, and install the tools.

🤖 **Claude does:** adds the data science packages to `Pipfile`:
- pandas, numpy, pyarrow (data tables and file format)
- scikit-learn, lightgbm (machine learning)
- shap (explanations)
- matplotlib, seaborn (charts)
- jupyter, ipykernel (notebooks)
- joblib (saving models)

It also updates `.gitignore` so `data/` isn't committed.

🧑 **You do:**
1. Open VS Code in `d:\weather1`, then open a terminal (**Terminal → New Terminal**).
2. Save the current work in git. Nothing has been committed since the first commit:
   ```powershell
   git add .
   git status            # read the list: .env and db.sqlite3 must NOT appear
   git commit -m "Django version with heavy rainfall risk detection"
   ```
   If `.env` appears in the list, **stop** and tell Claude.
3. Make a separate branch for the ML work, so `main` stays working:
   ```powershell
   git checkout -b ml-features
   ```
4. Tell Claude: *"Start Phase 0"*. After Claude edits the Pipfile, run:
   ```powershell
   pipenv install --dev
   ```
   This can take 5–10 minutes.
5. In VS Code, install the extensions **Python** and **Jupyter** (both by Microsoft):
   Extensions icon on the left, search, Install.
6. Press `Ctrl+Shift+P`, choose **Python: Select Interpreter**, and pick the one with
   **weather1** in its name (the pipenv environment).

✅ **Check:**
- [ ] `git log --oneline` shows your new commit
- [ ] `git branch` shows `* ml-features`
- [ ] `pipenv run python -c "import pandas, sklearn, lightgbm, shap; print('ok')"` prints `ok`
- [ ] `pipenv run python manage.py runserver` still runs, and the site still works

🎓 **Learn:** *Git* takes snapshots of your project. A *branch* is a parallel copy where you can
experiment safely. *Pipenv* keeps this project's Python packages separate from the rest of your computer.

---

## Phase 1: Build the local dataset (Data Ingestion)

🎯 **Goal:** download 10 years of **hourly** weather for each city and store it on your computer.
This is your project's own dataset. It's what makes this a data science project rather than an API demo.

🤖 **Claude does:**
- `python manage.py download_weather`: downloads each city year by year from the Open-Meteo
  archive, saves `data/raw/<city>.parquet`, skips files it already has, waits between requests
  (to stay within the free limit) and retries on errors.
- Also downloads each city's **elevation** (needed in Phase 7).
- Writes `data/raw/manifest.json` with what was downloaded, when, the row counts and the missing values.

🧑 **You do:**
1. Decide **D1** and **D2** (or accept the defaults).
2. Run:
   ```powershell
   pipenv run python manage.py download_weather
   ```
   Expect about 5–10 minutes for 10 cities. Keep the internet connection on.
3. If it stops halfway (Wi-Fi drop, "429 Too Many Requests"), run the same command again.
   It continues where it stopped. If you still get 429, wait an hour: the free limit is
   about 10,000 calls per day, and one city-decade counts as about 300.

✅ **Check:**
- [ ] The folder `data/raw/` has one `.parquet` file per city
- [ ] `data/raw/manifest.json` shows about 87,000 rows per city for 10 years
- [ ] Run `pipenv run python manage.py download_weather --summary`. It prints a table of cities, rows,
      date range and missing values. Copy it into your report.

🎓 **Learn:**
- **Parquet** is a compact file format for tables, much smaller and faster than CSV.
- **ERA5 reanalysis** is our source. It's a reconstruction of past weather made by the European weather
  centre (ECMWF) by combining observations with a weather model, on a grid of about 25 km.
  Say this honestly in your report: it is **not** raw weather-station data.
- **Open-Meteo terms:** the API is free for non-commercial use. Credit "Weather data by Open-Meteo.com"
  in the report and the website footer.

---

## Phase 2: Clean and explore the data (Preprocessing + EDA)

🎯 **Goal:** understand the data, clean it the way slide 2 promises (missing-value imputation, noise
filtering, spatial normalization), and produce charts for the report.

🤖 **Claude does:**
- `notebooks/01_eda.ipynb` (EDA = exploratory data analysis), with a plain-English explanation above every cell:
  - Data overview: rows, columns and missing values for each city
  - **Preprocessing:**
    - Fill short gaps (up to 3 h) in *input* variables by time interpolation. Longer gaps are dropped.
    - **Rainfall used as the answer to predict is never filled in.** Same rule as the app: missing ≠ 0.
    - **Noise filtering:** clip impossible values (negative rain, humidity above 100%) and flag extreme outliers.
    - **Spatial normalization:** scale soil moisture to 0–100% per city, so a coastal city and a
      desert city can be compared.
  - Charts:
    - rain by month (the monsoon pattern)
    - rain by hour of day
    - how often heavy rain happens in each city
    - how pressure, humidity and dew point behave in the hours *before* heavy rain
    - correlation heatmap
  - **Choosing the targets** (what the model predicts), backed by event counts:
    - **T6:** at least 25 mm of rain in the next 6 hours
    - **T24:** at least 64.5 mm in the next 24 hours (IMD "heavy rain")
- The same cleaning steps also go into `weather_ml/features.py`, so the website uses identical logic.
- Charts are saved automatically to `reports/figures/`.

🧑 **You do:**
1. In VS Code, open `notebooks/01_eda.ipynb`.
2. Top right, **Select Kernel**: choose the **weather1** pipenv environment.
3. Click **Run All**. Wait until every cell has a ✓, then scroll through and read the explanations.
4. Write down 3–5 findings in your own words. For example: *"Mumbai gets 80% of its rain in
   June–September"*. These go in your report.

✅ **Check:**
- [ ] The notebook runs top to bottom with no red error boxes
- [ ] `reports/figures/` contains about 8–10 PNG charts
- [ ] The "Target counts" cell shows at least ~200 positive T24 events in total across cities
      (if fewer, tell Claude and we'll adjust the thresholds or add wetter cities)
- [ ] You can explain the monsoon chart in one sentence

🎓 **Learn:**
- **Imputation** means filling missing values.
- **Feature** means an input to the model; **target** means what the model predicts.
- **Class imbalance:** heavy rain is rare, so the model sees about 100× more "no" examples than "yes".
- **Correlation** measures how strongly two things move together. It doesn't prove one causes the other.

---

## Phase 3: Heavy-rain prediction model (Core Feature 01)

🎯 **Goal:** train models that answer *"what is the probability of heavy rain in the next 6 / 24 hours?"*
from current and recent weather. This is the gradient-boosting model from slide 3.

🤖 **Claude does:**
- **Features** (inputs, matching slide 3's wording):
  - Pressure: current, change over the last 3 / 6 / 24 h ("pressure gradient")
  - Humidity and dew point, plus their 6 h change ("humidity influx")
  - Wind as east–west and north–south components ("wind velocity vectors")
  - Rain in the last 1 / 3 / 6 / 24 h, cloud cover, soil moisture
  - Month and hour, encoded as a circle so December sits next to January
  - City elevation
- **Time-based split:** train on 2015–2021, validate on 2022, test on 2023–2024.
  The model never sees the future while learning, so the score is honest.
- **Four models compared:**
  - Baseline 1: always predict "no"
  - Baseline 2: the current rule-based system
  - Logistic regression
  - Random forest
  - **LightGBM gradient boosting** (expected best)
- **Metrics:**
  - precision, recall, F1, PR-AUC, ROC-AUC
  - Brier score (how good the probabilities are)
  - confusion matrix
  - the scores meteorologists use: probability of detection (POD), false alarm ratio (FAR) and
    critical success index (CSI)
- **Alert threshold** chosen on the validation year (for example "alert when the probability is above 0.35"),
  trading missed storms against false alarms.
- `notebooks/02_rain_model.ipynb` (explained step by step), plus `python manage.py train_models`, which does
  the same thing in one command.
- Saves `models/rain_t6.txt`, `models/rain_t24.txt` and `models/metrics.json` (all scores, dates, data used).

🧑 **You do:**
1. `pipenv run python manage.py train_models`, which takes about 2–10 minutes.
2. Open `notebooks/02_rain_model.ipynb`, then **Run All**, then read it.
3. Open `models/metrics.json`. These are your **real** results. Copy them into the report and slides.

✅ **Check:**
- [ ] Both model files exist in `models/`
- [ ] LightGBM beats both baselines on F1 and PR-AUC (if not, tell Claude; that's a finding to investigate)
- [ ] The test scores are not suspiciously perfect (F1 above 0.95 usually means a bug where the model
      was shown the answer; Claude has a check for this)
- [ ] You can say, in your own words, what precision and recall mean for a flood alert

🎓 **Learn:**
- **Precision:** of the alerts we raised, how many were real.
- **Recall:** of the real storms, how many we caught.
- **F1:** a balance of the two.
- **Overfitting:** the model memorises the training years and fails on new years. That's why we test on unseen years.
- **Gradient boosting:** many small decision trees, each fixing the previous ones' mistakes.
- **Data leakage:** accidentally giving the model information from the future. It's the most common
  student-project mistake, and our time split prevents it.

---

## Phase 4: Model comparison and temperature forecasting (Core Feature 05)

🎯 **Goal:** reproduce slide 7's table with **real** numbers: temperature error (RMSE), rain-detection
score and prediction time for each model.

🤖 **Claude does:**
- A temperature model: predict the temperature **24 hours ahead**, using linear regression, random forest
  and LightGBM (plus the LSTM if Phase 10 is done).
  - Baseline: "same as 24 h ago" (persistence). Every model must beat it to be worth anything.
- Measures RMSE and MAE (°C), the rain F1 / PR-AUC from Phase 3, and inference time in ms per prediction.
- `notebooks/03_model_comparison.ipynb` builds the table and charts (predicted vs actual, error by month).
- Writes the table into `models/metrics.json`.
- A new **"Model performance"** page on the website shows this table and charts, read live from `metrics.json`.

🧑 **You do:**
1. `pipenv run python manage.py train_models --temperature`
2. Run the notebook and look at the table.
3. Replace the made-up numbers on slide 7 with these.

✅ **Check:**
- [ ] Every model's RMSE is lower than the persistence baseline
- [ ] The website's "Model performance" page shows the same numbers as the notebook

🎓 **Learn:**
- **RMSE:** average prediction error in °C, where big mistakes count extra.
- **Baseline:** the dumbest reasonable method. A model only matters if it beats this.
- **Trade-off:** a more complex model is slower. Inference time shows this.

---

## Phase 5: Put the ML into the website + historical replay

🎯 **Goal:** the Heavy Rainfall Risk page shows the **ML probability** next to the rule-based risk.
A **"replay a past date"** mode lets you demo a real monsoon storm in December.

🤖 **Claude does:**
- `weather_ml/predict.py`:
  - loads the models once when the server starts
  - builds the same features from live API data (the forecast API with `past_days=2`, so the
    "last 24 h" inputs exist)
  - predicts
- Extends `/rainfall-risk/api/`: adds `ml: {prob_6h, prob_24h, alert, model_version}`.
- **Replay mode:** `/rainfall-risk/api/?city=Mumbai&date=2024-07-08` uses archive data for that date
  instead of the live forecast. It shows what the system *would have said*, next to what actually fell.
  This is great for demos and for showing correct predictions.
- UI:
  - ML probability gauges (6 h / 24 h)
  - an "ML alert" badge
  - a date picker for replay
  - "Predicted vs actual" in replay mode
- Handles a missing model file gracefully: the page still works with rules only.
  Tests cover features, prediction and replay.

🧑 **You do:**
1. `pipenv run python manage.py test`: all tests must pass.
2. `pipenv run python manage.py runserver`, then open the Heavy rainfall risk page.
3. Try a **live** city, then **replay** these: Mumbai 2024-07-08, Chennai 2023-12-04 (Cyclone Michaung),
   Guwahati 2022-06-16. Claude will confirm good demo dates from the data in Phase 2.

✅ **Check:**
- [ ] Live search shows ML probabilities (low in December is correct)
- [ ] Replay of a known storm shows high probability *and* high actual rainfall
- [ ] If you rename `models/` temporarily, the page still loads and shows "ML model unavailable"

🎓 **Learn:**
- **Training/serving skew:** if the website computed features differently from training, predictions
  would be garbage. That's why one shared `features.py` is used in both places.
- **Backtesting:** replaying the model on past dates to see how it would have done.

---

## Phase 6: Dynamic flood-risk indicator (Core Feature 02)

🎯 **Goal:** the 3-level flood indicator from slide 4: Low / Moderate / Critical.

🤖 **Claude does:**
- `weather_ml/flood.py` combines four things:
  1. **Relative soil saturation** (0–100%): today's soil moisture compared with that location's 10-year
     range (from local data, i.e. spatial normalization)
  2. **Antecedent rain:** rain that already fell in the last 72 h (wet ground floods faster)
  3. **Forecast rain** in the next 24 h
  4. **ML heavy-rain probability** (Phase 5)
- Levels, following the slide:
  - **Level 1, Low:** saturation below 40% and no heavy rain expected
  - **Level 2, Moderate:** saturation 40–75%, or moderate rain expected
  - **Level 3, Critical:** saturation above 75% **and** heavy rain likely, or extreme rain
- Every level shows *why* (which conditions triggered it).
- Backtest: how often Level 3 occurred on historical days with known flooding (the Mumbai / Chennai dates).
- A flood card on the dashboard.

🧑 **You do:** run the server, check a few cities live and in replay mode, and read the "why" text.

✅ **Check:**
- [ ] Dry cities in December show Level 1
- [ ] Replays of known flood dates show Level 2–3
- [ ] Tests pass

🎓 **Learn:**
- **Composite index:** combining several signals into one score.
- **Antecedent moisture:** wet ground can't absorb more water, so the same rain floods more.
- **Limitation (say it in the viva):** real flood forecasting also needs river levels and drainage maps,
  which we don't have. Ours is a *risk indicator*, not a flood forecast.

---

## Phase 7: Location-wise risk map (Core Feature 03)

🎯 **Goal:** the interactive map from slide 5. It shows zones around the searched city, each with a
colour-coded risk score from 0 to 10.

🤖 **Claude does:**
- **Leaflet.js** map (free, using OpenStreetMap tiles with the required attribution) on a new
  **"Risk map"** page.
- Zones: a grid of about 9–25 points around the city, roughly 5–10 km apart, named by direction
  (Center, North, North-East, …) or by the nearest town.
- For each zone, Django gathers:
  - forecast rain
  - soil moisture
  - **elevation** (Open-Meteo Elevation API)
  - **slope** (from neighbouring elevations)
- Zone score from 0 to 10 = weighted mix of rain, saturation and terrain. Low-lying and flat areas score
  higher, because water collects there. The weights are documented and adjustable.
- Optional (stretch): distance to rivers and water bodies from OpenStreetMap, to match the
  slide's "drainage density".
- A zone table like the one on the slide, and refresh on new search.
- Results cached so the API isn't hammered.

🧑 **You do:** open the Risk map page, search a few cities, click zones, and compare a hilly city
(Shillong) with a flat coastal one (Kolkata).

✅ **Check:**
- [ ] The map loads with coloured zones and a working table
- [ ] Clicking a zone shows its rain, saturation, elevation, slope and score
- [ ] It works on a phone-sized screen (shrink the browser window)

🎓 **Learn:**
- **GIS:** working with location data.
- **Elevation and slope:** water flows downhill and pools in flat, low areas.
- **Vulnerability score:** a weighted index. Be ready to justify the weights, or show they can be adjusted.

---

## Phase 8: Explainable AI assistant (Core Feature 04)

🎯 **Goal:** the chat assistant from slide 6. Ask *"Why is the risk high?"* and get an answer such as:
*"65% because of 70 mm accumulated rain in 3 hours, 35% because of saturated soil"*.

🤖 **Claude does:**
- **SHAP explanations:** for each prediction, LightGBM gives each feature's contribution.
  These are converted into percentages and plain sentences.
- A **SHAP summary chart** for the report (which features matter most overall).
- A **chat panel** on the risk page. The default is **rule-based** (decision D3): it recognises
  questions such as:
  - "why…"
  - "will it flood tonight / tomorrow"
  - "what should I do"
  - "how sure are you"
  - "compare with yesterday"

  It answers from the real numbers, SHAP values and flood level. It's free, works offline and never
  invents facts.
- Optional, if you choose an LLM in D3: an Anthropic API version that rephrases the same facts naturally.
  It is only given the computed numbers, so it can't make things up. It needs an API key in `.env`.
  Claude shows you how to get the key and estimates the cost.

🧑 **You do:** ask the assistant 10 different questions during live and replay demos.
Write down any it answers badly and send them to Claude to improve.

✅ **Check:**
- [ ] "Why is the risk high?" gives percentages that add up to about 100%
- [ ] The explanations agree with the numbers on screen
- [ ] An unknown question gets a polite "I can answer questions about…" reply, not an error

🎓 **Learn:**
- **Explainable AI (XAI):** showing *why* a model decided something.
- **SHAP:** a fair way to split a prediction among its inputs, based on game theory.
- **Why it matters:** people don't trust or act on alerts they don't understand.

---

## Phase 9: Testing, report, slides, viva prep

🎯 **Goal:** everything works end to end, and you can present and defend it.

🤖 **Claude does:**
- A full test pass and fixes.
- **Model card** (`reports/model_card.md`): data, features, metrics, limitations, intended use.
- A report outline with every chart and table in place.
- **Updated slide content:** real numbers, corrected claims (section 0) and the updated stack.
- **Demo script:** a 5-minute click-by-click walkthrough, using replay dates so the demo works in any season.
- **Viva Q&A sheet:** about 30 likely examiner questions with simple answers. For example:
  - "Why not accuracy?"
  - "How do you avoid leakage?"
  - "Why is ERA5 OK?"
  - "What are the limitations?"
- A README with full setup from zero.

🧑 **You do:**
1. Fresh-machine test: clone the repo into a new folder and follow the README exactly.
   If any step fails, tell Claude.
2. Rehearse the demo script twice.
3. Read the viva sheet and explain each answer **in your own words** to a friend.
4. Merge into main once you're happy:
   ```powershell
   git checkout main
   git merge ml-features
   ```

✅ **Check:**
- [ ] `pipenv run python manage.py test` passes
- [ ] The fresh-clone setup works by following the README alone
- [ ] Every number on the slides matches `models/metrics.json`
- [ ] You can explain each of the 5 features without reading notes

---

## Phase 10 (optional): LSTM neural network

Only if you choose it in D4 and have time.

**Claude adds:** PyTorch (CPU), a small LSTM that reads the last 48 hours as a sequence, and trains on
the same split. Its results join the comparison table. Honest expectation: on this data it may **not**
beat LightGBM. That's a perfectly good finding to report. Training on a laptop CPU takes about 10–30 minutes.

---

## What to keep / commit

| Item | In git? | Why |
|---|---|---|
| Code, notebooks, `models/*.txt`, `models/metrics.json`, `reports/` | ✅ Yes | The site needs the trained models, and the report needs the figures |
| `data/raw`, `data/processed` | ❌ No | Large, and can be re-created with `download_weather` |
| `.env`, `db.sqlite3` | ❌ Never | Secret key / local database |

If your college wants the dataset submitted, Claude can make a zip of `data/processed/` for you.

---

## Glossary (quick reference)

| Term | Meaning |
|---|---|
| API | A web address a program calls to get data (Open-Meteo) |
| Dataset | The table of historical weather we downloaded |
| Feature / target | Model input / what the model predicts |
| Training / validation / test set | Years used to learn / to tune settings / for the final honest score |
| Baseline | The simplest method a real model must beat |
| Overfitting | Memorising training data instead of learning patterns |
| Leakage | Accidentally showing the model future information |
| Precision / recall / F1 | Alert correctness / storms caught / the balance of both |
| PR-AUC | Overall rare-event detection quality from 0 to 1 (higher is better) |
| RMSE | Average error size, with big errors weighted more |
| SHAP | Per-prediction "why" scores for each input |
| ERA5 | The global historical weather reconstruction our archive data comes from |

## When something breaks

| Symptom | What to do |
|---|---|
| `ModuleNotFoundError: pandas` (or another package) | Run `pipenv install --dev`, and check the VS Code interpreter / notebook kernel is **weather1** |
| Notebook says "kernel not found" | **Select Kernel → Python Environments → weather1…** |
| `429 Too Many Requests` while downloading | You hit the free limit. Wait an hour and re-run (it resumes) |
| Download very slow or timing out | Re-run, since it skips finished cities. Check your internet connection |
| Website shows "ML model unavailable" | Run `pipenv run python manage.py train_models` |
| Anything else | Copy the **full** error text (all of it) and paste it to Claude with the phase number |


---

## ✅ What was actually built (1-day version) vs the plan above

| Phase | Status | Where |
|---|---|---|
| 0 Setup | pipenv + packages done. **Git commit/branch is still yours to do** | Pipfile |
| 1 Dataset | Done: 7 cities, 2021–2025, 306,768 hourly rows | `data/raw/`, `manage.py download_weather` |
| 2 EDA / cleaning | Done as code + charts (no notebook, cut for time) | `weather_ml/features.py`, `manage.py make_figures`, `reports/figures/` |
| 3 Heavy-rain model | Done (LightGBM + 3 comparison models + 2 baselines) | `manage.py train_models`, `models/` |
| 4 Comparison + temperature | Done; website page "Model performance" | `/ml/metrics/`, `reports/RESULTS.md` |
| 5 ML in website + replay | Done: ML probabilities, replay date picker | `weather_ml/predict.py` |
| 6 Flood indicator | Done (3 levels) | `weather_ml/flood.py` |
| 7 Risk map | Done: 3×3 zones, Leaflet, live + replay | `weather_ml/zones.py` |
| 8 Assistant | Done: Gemini (if key) + built-in fallback, SHAP-style explanations | `weather_ml/assistant.py` |
| 9 Report/slides | Viva notes + results written; **slides are yours to update** | `reports/VIVA_NOTES.md` |
| 10 LSTM | Skipped by decision | — |

**Cut for time:** per-phase notebooks, SHAP library (LightGBM's own contributions are used), distance-to-river layer.
