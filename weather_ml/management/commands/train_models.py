"""
Train + evaluate the heavy-rain and temperature models on the LOCAL dataset (data/raw/).

Split by TIME (never random), so the test score is honest:
    train 2021-2023 | validation 2024 (tune alert threshold) | test 2025 (final score)
"""
import json
import time
import warnings
from datetime import datetime, timezone

import lightgbm as lgb
import numpy as np
import pandas as pd
from django.core.management.base import BaseCommand
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, mean_absolute_error,
                             mean_squared_error, precision_recall_curve, roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from weather_ml.cities import CITIES
from weather_ml.data import load_city_raw, load_manifest, models_dir
from weather_ml.features import (FEATURE_COLS, RAIN_T6_MM, RAIN_T24_MM, add_targets,
                                 build_features, clean)

warnings.filterwarnings("ignore")
TRAIN_END, VAL_YEAR, TEST_YEAR = 2023, 2024, 2025
RULE_FEATURE = {"y6": "rain_6h", "y24": "rain_24h"}   # rule baseline: "recent rain >= threshold -> alert"
RULE_THRESH = {"y6": RAIN_T6_MM, "y24": RAIN_T24_MM}


def best_f1_threshold(y, p):
    prec, rec, thr = precision_recall_curve(y, p)
    f1 = 2 * prec[:-1] * rec[:-1] / np.maximum(prec[:-1] + rec[:-1], 1e-9)
    i = int(np.nanargmax(f1)) if len(f1) else 0
    return float(thr[i]) if len(thr) else 0.5


def class_metrics(y, p, thr):
    y = np.asarray(y).astype(int)
    pred = (np.asarray(p) >= thr).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum()); fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    out = {
        "threshold": round(float(thr), 4), "precision": round(precision, 4), "recall": round(recall, 4),
        "f1": round(f1, 4), "csi": round(tp / (tp + fp + fn), 4) if tp + fp + fn else 0.0,
        "far": round(fp / (tp + fp), 4) if tp + fp else 0.0,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }
    if len(set(y)) > 1:
        out["pr_auc"] = round(float(average_precision_score(y, p)), 4)
        out["roc_auc"] = round(float(roc_auc_score(y, p)), 4)
        out["brier"] = round(float(brier_score_loss(y, np.clip(p, 0, 1))), 5)
    return out


def ms_per_prediction(predict_fn, X, n=100):
    row = X.iloc[[0]]
    predict_fn(row)
    t = time.perf_counter()
    for _ in range(n):
        predict_fn(row)
    return round((time.perf_counter() - t) / n * 1000, 2)


class Command(BaseCommand):
    help = "Train heavy-rain (6h, 24h) and temperature (24h ahead) models and save metrics."

    def handle(self, *args, **opts):
        manifest = load_manifest()
        if not manifest:
            self.stderr.write("No data. Run: python manage.py download_weather"); return
        frames, soil_stats = [], {}
        for slug in CITIES:
            if slug not in manifest:
                continue
            df = clean(load_city_raw(slug))
            feat = add_targets(build_features(df, manifest[slug]["elevation"]), df)
            feat["city"] = slug
            frames.append(feat)
            s = df["soil_moisture_0_to_7cm"].dropna()
            soil_stats[slug] = {"p5": float(s.quantile(.05)), "p95": float(s.quantile(.95))}
        data = pd.concat(frames)
        allsoil = pd.concat([clean(load_city_raw(s))["soil_moisture_0_to_7cm"] for s in soil_stats]).dropna()
        soil_stats["_global"] = {"p5": float(allsoil.quantile(.05)), "p95": float(allsoil.quantile(.95))}
        data = data.dropna(subset=FEATURE_COLS)
        yr = data.index.year
        split = {"train": yr <= TRAIN_END, "val": yr == VAL_YEAR, "test": yr == TEST_YEAR}
        self.stdout.write(f"Rows: train {split['train'].sum():,}  val {split['val'].sum():,}  test {split['test'].sum():,}")

        models_dir().mkdir(exist_ok=True)
        metrics = {"trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "split": {"train": f"2021-{TRAIN_END}", "validation": VAL_YEAR, "test": TEST_YEAR},
                   "cities": [manifest[s]["name"] for s in soil_stats if s != "_global"],
                   "rows": {k: int(v.sum()) for k, v in split.items()},
                   "targets": {"y6": f">= {RAIN_T6_MM} mm in next 6 h", "y24": f">= {RAIN_T24_MM} mm in next 24 h"},
                   "classification": {}, "temperature": {}, "feature_importance": {}}

        # ---------------- heavy rain classification ----------------
        for target in ("y6", "y24"):
            d = data.dropna(subset=[target])
            sp = {k: (v[d.index.isin(data.index)] if False else None) for k, v in split.items()}
            ytr, yva, yte = (d.loc[d.index.year <= TRAIN_END, target], d.loc[d.index.year == VAL_YEAR, target],
                             d.loc[d.index.year == TEST_YEAR, target])
            Xtr, Xva, Xte = (d.loc[ytr.index, FEATURE_COLS] if False else d[d.index.year <= TRAIN_END][FEATURE_COLS],
                             d[d.index.year == VAL_YEAR][FEATURE_COLS], d[d.index.year == TEST_YEAR][FEATURE_COLS])
            ytr, yva, yte = (d[d.index.year <= TRAIN_END][target], d[d.index.year == VAL_YEAR][target],
                             d[d.index.year == TEST_YEAR][target])
            self.stdout.write(f"\n== {target}: positives train {int(ytr.sum())}, val {int(yva.sum())}, test {int(yte.sum())}")
            res = {"positives": {"train": int(ytr.sum()), "val": int(yva.sum()), "test": int(yte.sum())},
                   "test_rows": int(len(yte)), "models": {}}

            # baseline 1: always "no heavy rain"
            res["models"]["Always 'no rain'"] = class_metrics(yte, np.zeros(len(yte)), 0.5) | {"ms": 0.0}
            # baseline 2: rule  (recent rain already above the threshold -> alert)
            rule_te = (Xte[RULE_FEATURE[target]] >= RULE_THRESH[target]).astype(float).values
            res["models"]["Rule (recent rain)"] = class_metrics(yte, rule_te, 0.5) | {"ms": 0.0}

            candidates = {}
            lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500, class_weight="balanced"))
            lr.fit(Xtr, ytr); candidates["Logistic Regression"] = lambda X, m=lr: m.predict_proba(X)[:, 1]
            rf = RandomForestClassifier(n_estimators=150, max_depth=8, min_samples_leaf=60, n_jobs=-1,
                                        class_weight="balanced_subsample", random_state=42)
            rf.fit(Xtr, ytr); candidates["Random Forest"] = lambda X, m=rf: m.predict_proba(X)[:, 1]
            # Small hyper-parameter search. Chosen ONLY by validation-year PR-AUC (test year never used).
            best, best_score, best_cfg = None, -1, None
            for leaves in (4, 8, 15):
                for mcs in (100, 300):
                    g = lgb.LGBMClassifier(n_estimators=800, learning_rate=0.03, num_leaves=leaves, min_child_samples=mcs,
                                           subsample=0.7, subsample_freq=1, colsample_bytree=0.6, reg_lambda=10,
                                           random_state=42, verbose=-1)
                    g.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="average_precision",
                          callbacks=[lgb.early_stopping(60, verbose=False)])
                    sc = average_precision_score(yva, g.predict_proba(Xva)[:, 1])
                    if sc > best_score:
                        best, best_score, best_cfg = g, sc, {"num_leaves": leaves, "min_child_samples": mcs, "trees": int(g.best_iteration_ or 0)}
            gbm = best
            res["lightgbm_config"] = best_cfg | {"val_pr_auc": round(float(best_score), 4)}
            self.stdout.write(f"  chosen LightGBM settings: {res['lightgbm_config']}")
            candidates["LightGBM (gradient boosting)"] = lambda X, m=gbm: m.predict_proba(X)[:, 1]

            for name, fn in candidates.items():
                thr = best_f1_threshold(yva, fn(Xva))          # threshold tuned on VALIDATION year only
                res["models"][name] = class_metrics(yte, fn(Xte), thr) | {"ms": ms_per_prediction(fn, Xte)}
                m = res["models"][name]
                self.stdout.write(f"  {name:<30} thr {thr:.3f}  P {m['precision']:.2f}  R {m['recall']:.2f}  "
                                  f"F1 {m['f1']:.2f}  PR-AUC {m.get('pr_auc', 0):.2f}")
            metrics["classification"][target] = res
            gbm.booster_.save_model(str(models_dir() / f"rain_{target}.txt"))
            metrics.setdefault("alert_threshold", {})[target] = res["models"]["LightGBM (gradient boosting)"]["threshold"]
            imp = pd.Series(gbm.booster_.feature_importance("gain"), index=FEATURE_COLS)
            metrics["feature_importance"][target] = {k: round(float(v), 1) for k, v in (imp / imp.sum() * 100).sort_values(ascending=False).items()}

        # ---------------- temperature 24 h ahead ----------------
        d = data.dropna(subset=["temp_next24"])
        tr, va, te = d[d.index.year <= TRAIN_END], d[d.index.year == VAL_YEAR], d[d.index.year == TEST_YEAR]
        rmse = lambda y, p: round(float(np.sqrt(mean_squared_error(y, p))), 3)
        t = {"test_rows": int(len(te)), "models": {}}
        t["models"]["Persistence (same as now)"] = {"rmse": rmse(te.temp_next24, te["temperature"]),
                                                    "mae": round(float(mean_absolute_error(te.temp_next24, te["temperature"])), 3), "ms": 0.0}
        reg = {
            "Linear Regression": LinearRegression(),
            "Random Forest": RandomForestRegressor(n_estimators=100, max_depth=14, min_samples_leaf=10, n_jobs=-1, random_state=42),
            "LightGBM (gradient boosting)": lgb.LGBMRegressor(n_estimators=600, learning_rate=0.05, num_leaves=63,
                                                              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=42, verbose=-1),
        }
        for name, m in reg.items():
            if name.startswith("LightGBM"):
                m.fit(tr[FEATURE_COLS], tr.temp_next24, eval_set=[(va[FEATURE_COLS], va.temp_next24)],
                      callbacks=[lgb.early_stopping(50, verbose=False)])
                m.booster_.save_model(str(models_dir() / "temp_next24.txt"))
            else:
                m.fit(tr[FEATURE_COLS], tr.temp_next24)
            pred = m.predict(te[FEATURE_COLS])
            t["models"][name] = {"rmse": rmse(te.temp_next24, pred), "mae": round(float(mean_absolute_error(te.temp_next24, pred)), 3),
                                 "ms": ms_per_prediction(lambda X, mm=m: mm.predict(X), te[FEATURE_COLS])}
            self.stdout.write(f"  temp {name:<30} RMSE {t['models'][name]['rmse']:.2f} C")
        metrics["temperature"] = t

        (models_dir() / "meta.json").write_text(json.dumps({
            "features": FEATURE_COLS, "soil_stats": soil_stats,
            "elevation": {s: manifest[s]["elevation"] for s in soil_stats if s != "_global"},
            "coords": {s: [manifest[s]["lat"], manifest[s]["lon"]] for s in soil_stats if s != "_global"},
        }, indent=2), encoding="utf-8")
        (models_dir() / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        self.write_results(metrics)
        self.stdout.write(self.style.SUCCESS("\nSaved models/*.txt, models/meta.json, models/metrics.json, reports/RESULTS.md"))

    def write_results(self, m):
        """Human-readable results file: copy these numbers into your report/slides (they are measured, not invented)."""
        from pathlib import Path
        from django.conf import settings
        L = [f"# Measured results (auto-generated {m['trained_at']})", "",
             f"Cities: {', '.join(m['cities'])}. Train {m['split']['train']}, tune {m['split']['validation']}, test {m['split']['test']} "
             f"(rows: {m['rows']}). The test year was never used for training or tuning.", ""]
        for t, title in (("y24", "Heavy rain in next 24 h"), ("y6", "Heavy rain in next 6 h")):
            r = m["classification"][t]
            L += [f"## {title} ({m['targets'][t]})", f"Test events: {r['positives']['test']} of {r['test_rows']} hours.", "",
                  "| Model | Precision | Recall | F1 | PR-AUC | ROC-AUC | Alert level | ms |", "|---|---|---|---|---|---|---|---|"]
            for n, v in r["models"].items():
                L.append(f"| {n} | {v['precision']} | {v['recall']} | {v['f1']} | {v.get('pr_auc','-')} | {v.get('roc_auc','-')} | {v['threshold']} | {v['ms']} |")
            L.append("")
        L += ["## Temperature 24 h ahead", "", "| Model | RMSE (C) | MAE (C) | ms |", "|---|---|---|---|"]
        for n, v in m["temperature"]["models"].items():
            L.append(f"| {n} | {v['rmse']} | {v['mae']} | {v['ms']} |")
        out = Path(settings.BASE_DIR) / "reports" / "RESULTS.md"
        out.parent.mkdir(exist_ok=True)
        out.write_text("\n".join(L) + "\n", encoding="utf-8")
