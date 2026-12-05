from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from . import services
from .services import (
    LocationNotFoundError,
    WeatherServiceError,
    calculate_rainfall_risk,
    rolling_sums,
)


class RollingSumTests(SimpleTestCase):
    def test_basic(self):
        self.assertEqual(rolling_sums([1, 2, 3, 4], 3), [None, None, 6, 9])

    def test_missing_value_invalidates_window(self):
        self.assertEqual(rolling_sums([1, None, 3, 4, 5], 3), [None, None, None, None, 12])


class CalculateRainfallRiskTests(SimpleTestCase):
    def test_empty_and_invalid_input(self):
        for bad in ([], None, "abc", {}, [None, None, None], ["a", "b", "c"]):
            r = calculate_rainfall_risk(bad)
            self.assertEqual(r["risk_category"], "Unknown", bad)
            self.assertEqual(r["risk_score"], 0)
            self.assertIsNone(r["max_3h_mm"])
            self.assertTrue(r["warnings"])

    def test_fewer_than_three_values(self):
        r = calculate_rainfall_risk([30, 30])
        self.assertEqual(r["risk_category"], "Unknown")

    def test_missing_is_not_zero(self):
        # With None treated as 0 the window [10, None, 20] would sum to 30 -> High.
        r = calculate_rainfall_risk([10, None, 20])
        self.assertEqual(r["risk_category"], "Unknown")
        self.assertIsNone(r["max_3h_mm"])

    def test_window_with_gap_is_skipped_but_others_count(self):
        r = calculate_rainfall_risk([None, 1, 1, 1, 2, 2, 2])
        self.assertEqual(r["max_3h_mm"], 6.0)
        self.assertEqual(r["risk_category"], "Low")

    def test_boundaries_3h(self):
        cases = {7.4: "Low", 7.5: "Moderate", 24.9: "Moderate", 25: "High", 49.9: "High", 50: "Extreme"}
        for total, expected in cases.items():
            r = calculate_rainfall_risk([total, 0, 0])
            self.assertEqual(r["risk_category"], expected, total)
            self.assertEqual(r["risk_score"], {"Low": 1, "Moderate": 2, "High": 3, "Extreme": 4}[expected])

    def test_max_window_and_times(self):
        times = [f"2026-01-01T0{i}:00" for i in range(6)]
        r = calculate_rainfall_risk([0, 0, 10, 10, 10, 0], times=times)
        self.assertEqual(r["max_3h_mm"], 30.0)
        self.assertEqual(r["max_3h_window"], {"start": times[2], "end": times[4]})
        self.assertEqual(r["risk_category"], "High")

    def test_long_steady_rain_is_caught_by_24h_rule(self):
        # 6 mm/h for 20 h = 120 mm in 24 h (Extreme), but only 18 mm in any 3 h (Moderate).
        r = calculate_rainfall_risk([6] * 20 + [0] * 4)
        self.assertEqual(r["risk_3h"], "Moderate")
        self.assertEqual(r["risk_24h"], "Extreme")
        self.assertEqual(r["risk_category"], "Extreme")

    def test_negative_and_non_numeric_values_are_missing(self):
        r = calculate_rainfall_risk([-1, "5", float("nan"), True, 3, 3, 3])
        self.assertEqual(r["max_3h_mm"], 9.0)
        self.assertEqual(r["valid_hours"], 3)

    def test_custom_thresholds(self):
        r = calculate_rainfall_risk([5, 0, 0], thresholds_3h=[(1, "Moderate"), (4, "High"), (8, "Extreme")])
        self.assertEqual(r["risk_category"], "High")

    def test_confidence_from_probability_in_worst_window(self):
        rain = [0, 0, 10, 10, 10, 0]
        r = calculate_rainfall_risk(rain, hourly_prob=[100, 100, 70, 80, 90, 100])
        self.assertEqual(r["max_probability"], 90)
        self.assertEqual(r["confidence"], "High")
        self.assertEqual(calculate_rainfall_risk(rain, hourly_prob=[0, 0, 20, 10, 5, 0])["confidence"], "Low")
        self.assertEqual(calculate_rainfall_risk(rain)["confidence"], "Unknown")

    def test_low_data_quality_warning(self):
        r = calculate_rainfall_risk([1, 1, 1, None, None, None, None, None, None, None])
        self.assertEqual(r["data_quality_pct"], 30.0)
        self.assertTrue(any("available" in w for w in r["warnings"]))


class AlertTests(SimpleTestCase):
    def test_thunderstorm_alert(self):
        risk = calculate_rainfall_risk([0, 0, 0])
        alerts = services.generate_alerts(risk, [0, 95, 0], ["t0", "t1", "t2"])
        self.assertTrue(any(a["title"] == "Thunderstorm possible" for a in alerts))

    def test_recommendations_exist_for_every_category(self):
        for cat in ("Low", "Moderate", "High", "Extreme", "Unknown"):
            self.assertTrue(services.get_recommendations(cat))


def _fake_forecast(rain, prob=None, codes=None):
    n = len(rain)
    return {
        "time": [f"2026-01-01T{i % 24:02d}:00" for i in range(n)],
        "precipitation": rain,
        "probability": prob or [50] * n,
        "weather_code": codes or [3] * n,
        "timezone": "UTC",
    }


GEO = {"name": "Mumbai", "admin1": "Maharashtra", "country": "India",
       "latitude": 19.07, "longitude": 72.88, "timezone": "Asia/Kolkata"}


class RainfallApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("rainfall_detection:api")

    def test_url_path(self):
        self.assertEqual(self.url, "/rainfall-risk/api/")

    @mock.patch.object(services, "fetch_hourly_forecast")
    @mock.patch.object(services, "geocode_city", return_value=GEO)
    def test_success_shape(self, _geo, fetch):
        fetch.return_value = _fake_forecast([10, 10, 10] + [0] * 69)
        res = self.client.get(self.url, {"city": "Mumbai"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["location"]["name"], "Mumbai")
        self.assertEqual(data["summary"]["risk_category"], "High")
        self.assertEqual(data["summary"]["risk_score"], 3)
        self.assertEqual(data["summary"]["max_3h_mm"], 30.0)
        self.assertEqual(data["summary"]["expected_rain_24h_mm"], 30.0)
        self.assertEqual(len(data["hourly"]["time"]), 72)
        self.assertEqual(len(data["hourly"]["rolling_3h"]), 72)
        self.assertTrue(data["alerts"])
        self.assertTrue(data["recommendations"])

    @mock.patch.object(services, "fetch_hourly_forecast")
    @mock.patch.object(services, "geocode_city", return_value=GEO)
    def test_missing_values_not_zero(self, _geo, fetch):
        fetch.return_value = _fake_forecast([None] * 72)
        data = self.client.get(self.url, {"city": "Mumbai"}).json()
        self.assertEqual(data["summary"]["risk_category"], "Unknown")
        self.assertIsNone(data["summary"]["expected_rain_24h_mm"])

    def test_missing_city_400(self):
        self.assertEqual(self.client.get(self.url).status_code, 400)
        self.assertEqual(self.client.get(self.url, {"city": "   "}).status_code, 400)

    def test_overlong_city_400(self):
        self.assertEqual(self.client.get(self.url, {"city": "x" * 101}).status_code, 400)

    def test_post_not_allowed(self):
        self.assertEqual(self.client.post(self.url, {"city": "Mumbai"}).status_code, 405)

    @mock.patch.object(services, "geocode_city", side_effect=LocationNotFoundError("City not found."))
    def test_unknown_city_404(self, _geo):
        res = self.client.get(self.url, {"city": "asdfqwer"})
        self.assertEqual(res.status_code, 404)
        self.assertIn("error", res.json())

    @mock.patch.object(services, "fetch_hourly_forecast", side_effect=WeatherServiceError("timed out"))
    @mock.patch.object(services, "geocode_city", return_value=GEO)
    def test_upstream_failure_502(self, _geo, _fetch):
        res = self.client.get(self.url, {"city": "Mumbai"})
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.json()["error"], "timed out")

    @mock.patch.object(services, "geocode_city", side_effect=RuntimeError("boom"))
    def test_unexpected_error_500_hides_details(self, _geo):
        res = self.client.get(self.url, {"city": "Mumbai"})
        self.assertEqual(res.status_code, 500)
        self.assertNotIn("boom", res.json()["error"])
