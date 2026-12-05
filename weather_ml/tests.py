from datetime import date, timedelta
from unittest import mock

import numpy as np
import pandas as pd
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from . import assistant, predict, zones
from .features import FEATURE_COLS, add_targets, build_features, clean
from .flood import assess_flood, relative_saturation
from .predict import ReplayDateError, parse_replay_date


def make_df(hours=200, rain=None):
    idx = pd.date_range("2024-07-01", periods=hours, freq="h")
    df = pd.DataFrame({
        "precipitation": rain if rain is not None else np.zeros(hours),
        "relative_humidity_2m": 80.0, "dew_point_2m": 22.0, "pressure_msl": 1005.0, "cloud_cover": 60.0,
        "wind_speed_10m": 10.0, "wind_direction_10m": 180.0, "temperature_2m": 28.0,
        "soil_moisture_0_to_7cm": 0.3, "soil_moisture_7_to_28cm": 0.3}, index=idx)
    return df


class FeatureTests(SimpleTestCase):
    def test_all_feature_columns_present_and_no_target_leak(self):
        f = build_features(clean(make_df()), 100)
        self.assertEqual(list(f.columns), FEATURE_COLS)
        self.assertFalse(any(c.startswith(("fut_", "y6", "y24", "temp_next")) for c in f.columns))

    def test_features_only_look_backward(self):
        rain = np.zeros(200); a = make_df(rain=rain.copy())
        rain2 = rain.copy(); rain2[150:] = 50          # rain in the FUTURE of hour 100
        b = make_df(rain=rain2)
        fa, fb = build_features(clean(a), 0), build_features(clean(b), 0)
        pd.testing.assert_frame_equal(fa.iloc[:150], fb.iloc[:150])   # identical before the rain starts

    def test_missing_rain_is_not_zero(self):
        rain = np.ones(100); rain[50] = np.nan
        f = build_features(clean(make_df(100, rain)), 0)
        self.assertTrue(np.isnan(f["rain_3h"].iloc[50]))     # window containing the gap is NaN, not 2.0
        self.assertTrue(np.isnan(f["rain_3h"].iloc[52]))
        self.assertFalse(np.isnan(f["rain_3h"].iloc[53]))

    def test_short_gap_in_non_rain_input_is_interpolated_long_gap_is_not(self):
        df = make_df(100); df.loc[df.index[30:32], "pressure_msl"] = np.nan; df.loc[df.index[60:70], "pressure_msl"] = np.nan
        c = clean(df)
        self.assertFalse(c["pressure_msl"].iloc[30:32].isna().any())
        self.assertTrue(c["pressure_msl"].iloc[64:67].isna().all())

    def test_impossible_values_removed(self):
        df = make_df(50); df.iloc[5, df.columns.get_loc("relative_humidity_2m")] = 150; df.iloc[6, 0] = -3
        c = clean(df)
        self.assertTrue(np.isnan(c["precipitation"].iloc[6]))

    def test_targets_look_forward_only(self):
        rain = np.zeros(100); rain[10:16] = 5     # 30 mm over hours 10..15
        t = add_targets(build_features(clean(make_df(100, rain)), 0), clean(make_df(100, rain)))
        self.assertEqual(t["y6"].iloc[9], 1.0)    # hour 9 -> next 6 h (10..15) = 30 mm >= 25
        self.assertEqual(t["y6"].iloc[10], 1.0)   # hour 10 -> hours 11..16 hold 5 hours x 5 mm = 25 mm (boundary counts)
        self.assertEqual(t["y6"].iloc[11], 0.0)   # hour 11 -> hours 12..17 hold only 20 mm
        self.assertTrue(np.isnan(t["y6"].iloc[-1]))   # no future data -> NaN (never 0)


class FloodTests(SimpleTestCase):
    def test_levels(self):
        self.assertEqual(assess_flood(90, 0, 0, 0.001, 0.02)["level"], 1)       # wet ground alone is not flagged
        self.assertEqual(assess_flood(10, 0, 0, 0.0, 0.02)["level"], 1)
        self.assertEqual(assess_flood(80, 10, 40, 0.2, 0.02)["level"], 3)
        self.assertEqual(assess_flood(20, 0, 130, 0.0, 0.02)["level"], 3)       # extreme forecast
        self.assertEqual(assess_flood(50, 5, 20, 0.001, 0.02)["level"], 2)

    def test_unknown_inputs_do_not_crash(self):
        r = assess_flood(None, None, None, None, None)
        self.assertEqual(r["level"], 1)
        self.assertTrue(r["reasons"])

    def test_relative_saturation_clipped(self):
        meta = {"soil_stats": {"_global": {"p5": 0.1, "p95": 0.4}}, "coords": {}}
        self.assertEqual(relative_saturation(0.25, 0, 0, meta), 50.0)
        self.assertEqual(relative_saturation(0.9, 0, 0, meta), 100.0)
        self.assertEqual(relative_saturation(0.0, 0, 0, meta), 0.0)
        self.assertIsNone(relative_saturation(None, 0, 0, meta))


class ZoneTests(SimpleTestCase):
    def test_grid_is_3x3_around_centre(self):
        pts = zones.grid_points(30.0, 78.0)
        self.assertEqual(len(pts), 9)
        self.assertEqual([p["name"] for p in pts if p["row"] == 1 and p["col"] == 1], ["Center"])
        self.assertAlmostEqual(next(p for p in pts if p["name"] == "Center")["lat"], 30.0)

    def test_weights_sum_to_one_and_levels(self):
        self.assertAlmostEqual(sum(zones.ZONE_WEIGHTS.values()), 1.0)
        self.assertEqual(zones.level_for(1)[0], "Low"); self.assertEqual(zones.level_for(5)[0], "Medium"); self.assertEqual(zones.level_for(9)[0], "High")

    @mock.patch.object(zones, "http_json")
    def test_wet_low_flat_zone_scores_higher(self, http):
        n = 9
        def res(elev, rain):
            return {"elevation": elev, "hourly": {"precipitation": [rain / 24] * 24, "soil_moisture_0_to_7cm": [0.4] * 24}}
        results = [res(500, 0) for _ in range(n)]; results[0] = res(10, 120)      # zone 0: low and very wet
        http.return_value = results
        out = zones.compute_zones(30, 78, {"soil_stats": {"_global": {"p5": 0.1, "p95": 0.4}}, "coords": {}})
        scores = [z["score"] for z in out["zones"]]
        self.assertEqual(max(scores), scores[0])
        self.assertTrue(all(0 <= s <= 10 for s in scores))


class ReplayDateTests(SimpleTestCase):
    def test_validation(self):
        self.assertEqual(parse_replay_date("2025-08-19"), date(2025, 8, 19))
        for bad in ("", "abc", "2025-13-45", (date.today() + timedelta(days=1)).isoformat(), date.today().isoformat()):
            with self.assertRaises(ReplayDateError):
                parse_replay_date(bad)


class AssistantTests(SimpleTestCase):
    FACTS = {"location": "Mumbai", "rule_based": {"risk_category": "Extreme", "max_3h_mm": 37.1, "max_24h_mm": 136.5},
             "ml": {"prob_6h": 0.08, "prob_24h": 0.13, "snapshot": {"rain_24h": 128.3},
                    "explain": {"24h": {"raises_risk": [{"group": "Recent rainfall", "share_pct": 90}], "lowers_risk": [{"group": "Wind", "share_pct": 76}]}}},
             "flood": {"label": "Critical flood warning", "reasons": ["Soil saturation is 76%."], "saturation_pct": 76}}

    def test_why_uses_real_numbers(self):
        a = assistant.answer_rules("Why is the risk high?", self.FACTS)
        self.assertIn("90% recent rainfall", a); self.assertIn("13%", a)

    def test_flood_and_help_and_unknown(self):
        self.assertIn("Critical flood warning", assistant.answer_rules("will it flood tonight", self.FACTS))
        self.assertIn("Try:", assistant.answer_rules("tell me a joke", self.FACTS))

    def test_works_without_ml(self):
        facts = dict(self.FACTS, ml={"available": False}, flood=None)
        self.assertTrue(assistant.answer_rules("why", facts))

    def test_falls_back_when_no_key(self):
        with self.settings(GEMINI_API_KEY=""):
            r = assistant.answer("why?", self.FACTS)
        self.assertEqual(r["source"], "built-in")

    @mock.patch.object(assistant, "ask_gemini", return_value="Gemini says hi")
    def test_uses_gemini_when_available(self, _g):
        self.assertEqual(assistant.answer("why?", self.FACTS), {"answer": "Gemini says hi", "source": "gemini"})


GEO = {"name": "Mumbai", "admin1": "Maharashtra", "country": "India", "latitude": 19.07, "longitude": 72.88, "timezone": "Asia/Kolkata"}
ML = {"available": True, "mode": "live", "asof": "2026-01-01T10:00", "prob_6h": .1, "prob_24h": .2, "alert_6h": False, "alert_24h": True,
      "threshold_6h": .05, "threshold_24h": .07, "snapshot": {}, "explain": {"6h": {"raises_risk": [], "lowers_risk": []}, "24h": {"raises_risk": [], "lowers_risk": []}},
      "targets": {}, "flood": {"level": 1, "label": "Low risk", "reasons": [], "saturation_pct": 10}}


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()

    @mock.patch("weather_ml.views.ml_report", return_value=ML)
    @mock.patch("weather_ml.views.geocode_city", return_value=GEO)
    def test_predict_ok_and_cached(self, geo, ml):
        r = self.client.get(reverse("weather_ml:predict"), {"city": "Mumbai"})
        self.assertEqual(r.status_code, 200); self.assertTrue(r.json()["ml"]["available"])
        self.client.get(reverse("weather_ml:predict"), {"city": "Mumbai"})
        self.assertEqual(ml.call_count, 1)    # second call served from cache

    def test_validation_errors(self):
        self.assertEqual(self.client.get(reverse("weather_ml:predict")).status_code, 400)
        self.assertEqual(self.client.get(reverse("weather_ml:predict"), {"city": "x", "date": "2999-01-01"}).status_code, 400)
        self.assertEqual(self.client.get(reverse("weather_ml:zones")).status_code, 400)

    def test_chat_rules(self):
        self.assertEqual(self.client.get(reverse("weather_ml:chat")).status_code, 405)
        post = lambda body: self.client.post(reverse("weather_ml:chat"), body, content_type="application/json")
        self.assertEqual(post("not json").status_code, 400)
        self.assertEqual(post('{"city":"Mumbai","question":""}').status_code, 400)
        self.assertEqual(post('{"city":"Mumbai","question":"%s"}' % ("x" * 301)).status_code, 400)

    @mock.patch("weather_ml.views.build_rainfall_report", return_value={"summary": {"risk_category": "Low"}})
    @mock.patch("weather_ml.views.ml_report", return_value=ML)
    @mock.patch("weather_ml.views.geocode_city", return_value=GEO)
    def test_chat_answers_from_facts(self, *_):
        with self.settings(GEMINI_API_KEY=""):
            r = self.client.post(reverse("weather_ml:chat"), '{"city":"Mumbai","question":"will it flood tonight?"}', content_type="application/json")
        self.assertEqual(r.status_code, 200); self.assertIn("Low risk", r.json()["answer"])

    def test_metrics_endpoint(self):
        r = self.client.get(reverse("weather_ml:metrics"))
        self.assertIn(r.status_code, (200, 404))
        if r.status_code == 200:
            self.assertIn("classification", r.json()["metrics"])

    def test_home_page_still_served_with_static_links(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200); self.assertContains(r, "page-rainrisk"); self.assertContains(r, "page-riskmap")


class TrainedModelSanityTests(SimpleTestCase):
    """Runs only when models/ exist: the saved files must load and predict sensibly."""
    def test_models_predict_probabilities(self):
        models = predict.load_models()
        if models is None:
            self.skipTest("models not trained")
        X = build_features(clean(make_df(200)), 100).iloc[[150]]
        for k in ("y6", "y24"):
            p = float(models[k].predict(X[FEATURE_COLS])[0])
            self.assertTrue(0.0 <= p <= 1.0)
        self.assertEqual(models["meta"]["features"], FEATURE_COLS)
