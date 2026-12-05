# Measured results (auto-generated 2026-12-05T16:15:55+00:00)

Cities: Dehradun, Delhi, Mumbai, Chennai, Kolkata, Guwahati, Bengaluru. Train 2021-2023, tune 2024, test 2025 (rows: {'train': 183463, 'val': 61488, 'test': 61320}). The test year was never used for training or tuning.

## Heavy rain in next 24 h (>= 64.5 mm in next 24 h)
Test events: 310 of 61152 hours.

| Model | Precision | Recall | F1 | PR-AUC | ROC-AUC | Alert level | ms |
|---|---|---|---|---|---|---|---|
| Always 'no rain' | 0.0 | 0.0 | 0.0 | 0.0051 | 0.5 | 0.5 | 0.0 |
| Rule (recent rain) | 0.3161 | 0.3161 | 0.3161 | 0.1034 | 0.6563 | 0.5 | 0.0 |
| Logistic Regression | 0.2005 | 0.5677 | 0.2963 | 0.2782 | 0.9577 | 0.9693 | 0.97 |
| Random Forest | 0.1293 | 0.1226 | 0.1258 | 0.0982 | 0.9589 | 0.8458 | 52.88 |
| LightGBM (gradient boosting) | 0.2657 | 0.5581 | 0.36 | 0.3228 | 0.9751 | 0.073 | 1.01 |

## Heavy rain in next 6 h (>= 25.0 mm in next 6 h)
Test events: 245 of 61278 hours.

| Model | Precision | Recall | F1 | PR-AUC | ROC-AUC | Alert level | ms |
|---|---|---|---|---|---|---|---|
| Always 'no rain' | 0.0 | 0.0 | 0.0 | 0.004 | 0.5 | 0.5 | 0.0 |
| Rule (recent rain) | 0.2694 | 0.2694 | 0.2694 | 0.0755 | 0.6332 | 0.5 | 0.0 |
| Logistic Regression | 0.3147 | 0.298 | 0.3061 | 0.2071 | 0.9353 | 0.9987 | 2.32 |
| Random Forest | 0.1304 | 0.049 | 0.0712 | 0.1035 | 0.9379 | 0.9489 | 72.46 |
| LightGBM (gradient boosting) | 0.2303 | 0.1673 | 0.1939 | 0.1654 | 0.9436 | 0.1802 | 1.74 |

## Temperature 24 h ahead

| Model | RMSE (C) | MAE (C) | ms |
|---|---|---|---|
| Persistence (same as now) | 1.457 | 1.021 | 0.0 |
| Linear Regression | 1.386 | 0.999 | 0.71 |
| Random Forest | 1.373 | 0.986 | 47.43 |
| LightGBM (gradient boosting) | 1.348 | 0.977 | 1.18 |
