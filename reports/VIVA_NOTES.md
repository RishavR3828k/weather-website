# Viva & presentation notes (numbers are the REAL measured ones, see RESULTS.md)

## 1. 30-second summary
"WeatherScope predicts heavy rainfall and flood risk. I downloaded 5 years of hourly weather for 7 Indian cities
(Dehradun as the main one), cleaned it, built 27 features, and trained gradient-boosting models to predict
heavy rain in the next 6 and 24 hours. I tested them on a year the model never saw. The website shows the
prediction, a 3-level flood indicator, a zone-wise risk map, and an assistant that explains WHY."

## 2. Fix these slides in your PDF (the original numbers were not measured)
| Slide | Say this instead |
|---|---|
| 3 "94.2% precision", ">50 mm/h alert" | Heavy rain = **≥25 mm in 6 h** or **≥64.5 mm in 24 h** (IMD "heavy rain"). In 5 years of data no hour in these cities reached 50 mm/h, so 50 mm/h cannot be learned. |
| 3 "storm cell trajectory" | "6-hour and 24-hour ahead heavy-rain probability" (we have no radar). |
| 7 model table | Use the real table below. LSTM was not built (out of scope). |
| 8 stack | Django, Pandas, Scikit-learn, LightGBM, Leaflet.js, Chart.js, Gemini API (assistant wording). SHAP values come from LightGBM's built-in `pred_contrib`. |
| 2 "real-time sensor streams" | "Live Open-Meteo forecast API + 5-year ERA5 historical archive". Sensors/radar = future scope. |

## 3. Your real results (2025 = test year, never used for training/tuning)
**Heavy rain in next 24 h (≥64.5 mm)** – 310 event-hours out of 61,152 test hours
| Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|
| Always "no rain" | 0 | 0 | 0 | 0.01 |
| Rule (recent rain) | 0.32 | 0.32 | 0.32 | 0.10 |
| Logistic Regression | 0.20 | 0.57 | 0.30 | 0.28 |
| Random Forest | 0.13 | 0.12 | 0.13 | 0.10 |
| **LightGBM** | **0.27** | **0.56** | **0.36** | **0.32** |

**Heavy rain in next 6 h (≥25 mm)** – 245 events. Logistic Regression is best (F1 0.31, PR-AUC 0.21); LightGBM F1 0.19, PR-AUC 0.17. **Be upfront: the 6-hour model is weak.**
**Temperature 24 h ahead (RMSE °C):** persistence 1.46 · linear 1.39 · random forest 1.37 · **LightGBM 1.35** (MAE 0.98).

How to talk about them: "Heavy rain is rare (about 0.5% of hours), so accuracy is meaningless: a model that always says 'no rain' is 99.5% accurate.
I report precision, recall, F1 and PR-AUC. LightGBM catches about 56% of heavy-rain events 24 h ahead; about 1 in 4 of its alerts is real.
It is a decision-support indicator, not an official warning."

## 4. Demo script (works in any season; ~5 min)
1. **Overview** page: existing dashboard (archive + live data).
2. **Heavy rainfall risk** → search Dehradun (live). Explain: dry now → Low, ML <1%.
3. **Replay** Mumbai, date **2025-08-19**: Extreme risk, ML alert ✓, flood level 3, "why": 90% recent rainfall.
   Other good dates: Chennai **2025-12-02**, Guwahati **2025-05-30** (all caught). *Honest miss:* Dehradun **2025-02-28** and Delhi **2025-09-01** (model did not alert) – show it and explain limits.
4. Click "Why is the risk what it is?" in the assistant.
5. **Risk map**: same replay date (Guwahati 2025-05-30) → coloured zones; click a zone.
6. **Model performance** page: tables and charts = the real numbers.

## 5. Likely examiner questions (short answers)
1. **Where does the data come from?** Open-Meteo archive = ERA5 reanalysis (ECMWF), hourly, ~25 km grid. Not raw station data; it blends observations with a physics model. Stored locally in `data/raw/*.parquet`.
2. **Why not accuracy?** Heavy rain is ~0.5% of hours; "always no" scores 99.5%. Use precision/recall/F1/PR-AUC.
3. **Precision vs recall?** Precision: of the alerts, how many were real. Recall: of the real events, how many we caught.
4. **How did you avoid data leakage?** Split by time (train 2021–23, tune 2024, test 2025). Features only look backward; targets only forward. A unit test proves future rain never changes past features.
5. **Why is the alert threshold so low (7%)?** Probabilities of a rare event are small. The threshold was picked on the validation year to maximise F1, then applied unchanged to the test year.
6. **Why LightGBM?** Fast, strong on tabular data, handles missing values, gives per-feature contributions (explainability).
7. **Why does the 6 h model look weak?** Few independent events (storms last many hours, so hourly rows are correlated), and short-term convective storms need radar. We report it honestly.
8. **Missing data?** Short gaps (≤3 h) in non-rain inputs are interpolated; rain is never filled – a window with a gap is skipped (missing ≠ 0).
9. **How does the explanation work?** LightGBM `pred_contrib` gives each feature's push on the log-odds (SHAP-style). Features are grouped (rainfall, pressure, humidity, wind, soil…) and shown as % shares.
10. **Role of Gemini?** Only phrases the numbers our models computed. It is given a facts JSON and told not to invent. Without a key a built-in rule-based answer is used.
11. **Soil saturation?** Soil moisture scaled 0–100% per region (5th–95th percentile of the nearest trained city's history). 40% / 75% levels follow the slide.
12. **Flood indicator limits?** No river level or drainage data. It is a risk indicator combining soil wetness, past 72 h rain, forecast and ML probability.
13. **Risk map weights?** Rain 45%, saturation 25%, low elevation 20%, flat terrain 10%; adjustable in `zones.py`. Not calibrated against real flood maps (say so).
14. **Why replay mode?** Archives give actual past weather, so you can show how the system behaves on real storms in any season.
15. **Training/serving skew?** Live data comes from the forecast model, training data from ERA5; soil moisture in particular may differ slightly. Same feature code is used for both. Listed as a limitation.
16. **Limitations?** ERA5 not station data · 7 cities · 5 years · coarse grid · no radar · rare events · alerts have false alarms · not an official warning.
17. **Future work?** Radar/IoT sensors, more years and cities, calibration, LSTM/sequence models, flood maps from DEM + river data.

## 6. Files to show
`weather_ml/features.py` (features) · `management/commands/train_models.py` (training/evaluation) · `models/metrics.json` · `reports/RESULTS.md` · `reports/figures/*.png` (EDA charts) · `weather_ml/tests.py` (49 tests overall).
