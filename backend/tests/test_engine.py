import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["OSRM_URL"] = "http://127.0.0.1:9"  # force offline synthetic routes

from handlers.api import handler  # noqa: E402
from winterroute.commutes import next_request, should_alert  # noqa: E402
from winterroute.risk import safe_speed_kmh, segment_risk  # noqa: E402
from winterroute.planner import plan  # noqa: E402

KKR = {"lat": 29.9695, "lon": 76.8783, "name": "Kurukshetra"}
CHD = {"lat": 30.7333, "lon": 76.7794, "name": "Chandigarh"}
BASE = {"origin": KKR, "destination": CHD, "earliest": "2026-12-20T06:00:00+05:30",
        "deadline": "2026-12-20T11:00:00+05:30", "usual_departure": "2026-12-20T07:00:00+05:30",
        "mode": "simulated"}
NOW = 1797710400  # 2026-12-19T20:00Z, fixed for determinism


class RiskModel(unittest.TestCase):
    def test_fog_raises_risk_and_lowers_speed(self):
        clear = segment_risk({"visibility": 10000, "temperature_2m": 12}, "car")
        fog = segment_risk({"visibility": 60, "temperature_2m": 12}, "car")
        self.assertLess(clear["risk"], 5)
        self.assertGreater(fog["risk"], 60)
        self.assertLess(fog["safe_speed"], 40)
        self.assertEqual(fog["dominant"], "visibility")

    def test_safe_speed_monotonic(self):
        speeds = [safe_speed_kmh(v, 2.0, 4.5) for v in (30, 100, 300, 1000)]
        self.assertEqual(speeds, sorted(speeds))

    def test_two_wheeler_more_exposed_to_air_and_cold(self):
        wx = {"visibility": 5000, "temperature_2m": 4, "us_aqi": 320, "wind_speed_10m": 10}
        self.assertGreater(segment_risk(wx, "two_wheeler")["risk"], segment_risk(wx, "car")["risk"])

    def test_ice(self):
        wx = {"visibility": 5000, "temperature_2m": -2, "relative_humidity_2m": 98}
        self.assertEqual(segment_risk(wx, "car")["dominant"], "ice")


class Planner(unittest.TestCase):
    def test_recommends_later_than_dawn_fog(self):
        r = plan(dict(BASE), now=NOW)
        self.assertGreater(r["recommended"]["depart"], r["baseline"]["depart"])
        self.assertLess(r["recommended"]["risk"], r["baseline"]["risk"])
        self.assertTrue(r["recommended"]["feasible"])
        self.assertLessEqual(r["recommended"]["arrive"], 1797744600 - 600)  # deadline - buffer
        self.assertIn("Simulated weather scenario for demonstration, not a real forecast.", r["warnings"])

    def test_tight_deadline_forces_early_departure(self):
        r = plan({**BASE, "deadline": "2026-12-20T08:15:00+05:30"}, now=NOW)
        self.assertLessEqual(r["recommended"]["arrive"], 1797734700 - 600)

    def test_impossible_deadline_warns(self):
        r = plan({**BASE, "deadline": "2026-12-20T06:30:00+05:30"}, now=NOW)
        self.assertTrue(any("No departure" in w for w in r["warnings"]))

    def test_uncertainty_band_contains_score(self):
        r = plan(dict(BASE), now=NOW)
        for o in r["grid"]:
            self.assertLessEqual(o["risk_low"], o["risk"])
            self.assertGreaterEqual(o["risk_high"], o["risk"])

    def test_cautious_not_riskier_than_fast(self):
        c = plan({**BASE, "tolerance": "cautious"}, now=NOW)["recommended"]
        f = plan({**BASE, "tolerance": "fast"}, now=NOW)["recommended"]
        self.assertLessEqual(c["risk"], f["risk"])


class Api(unittest.TestCase):
    def call(self, method, path, body=None):
        return handler({"rawPath": path, "requestContext": {"http": {"method": method}},
                        "body": json.dumps(body) if body else None})

    def test_plan_endpoint(self):
        resp = self.call("POST", "/plan", {**BASE, "explain": False})
        self.assertEqual(resp["statusCode"], 200)
        body = json.loads(resp["body"])
        self.assertEqual(body["explanation"]["source"], "template")
        self.assertIn("Leave at", body["explanation"]["text"])

    def test_bad_input(self):
        resp = self.call("POST", "/plan", {"origin": {"lat": 999, "lon": 0}, "destination": CHD})
        self.assertEqual(resp["statusCode"], 400)


class Commutes(unittest.TestCase):
    def test_next_request_rolls_to_tomorrow(self):
        c = {"origin": KKR, "destination": CHD, "deadline_local": "10:30", "earliest_local": "06:00"}
        req, date = next_request(c, NOW)  # 01:30 IST on 20 Dec
        self.assertEqual(date, "2026-12-20")
        self.assertTrue(req["earliest"].startswith("2026-12-20T06:00"))

    def test_should_alert(self):
        prev = {"date": "2026-12-20", "risk_level": "low", "depart": 0}
        self.assertTrue(should_alert(prev, {"date": "2026-12-20", "risk_level": "high", "depart": 0})[0])
        self.assertFalse(should_alert(prev, {"date": "2026-12-20", "risk_level": "low", "depart": 900})[0])



FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


class OpenMeteoParsing(unittest.TestCase):
    """Parses real Open-Meteo multi-location responses captured on 2026-12-19."""

    def test_fetch_merges_weather_and_air_quality(self):
        from unittest import mock
        from winterroute import forecast as fc

        def fake(url, timeout=15):
            name = "openmeteo_aq.json" if "air-quality" in url else "openmeteo_weather.json"
            with open(os.path.join(FIXTURES, name)) as fh:
                return json.load(fh)

        with mock.patch.object(fc, "_get_json", side_effect=fake):
            f = fc.fetch_open_meteo([(30.0, 76.9), (30.7, 76.8)])
        self.assertEqual(len(f.cells), 2)
        cell = next(iter(f.cells.values()))
        self.assertEqual(len(cell["us_aqi"]), len(cell["time"]))
        wx = f.sample(30.0, 76.9, cell["time"][3] + 1800)
        for key in ("visibility", "temperature_2m", "us_aqi", "lead_hours"):
            self.assertIn(key, wx)
        self.assertIsNotNone(segment_risk(wx, "car")["risk"])


class InputHardening(unittest.TestCase):
    def test_zero_step_is_clamped_not_infinite(self):
        r = plan({**BASE, "step_min": 0}, now=NOW)
        self.assertEqual(r["departures"][1] - r["departures"][0], 300)

    def test_rejects_bad_mode_and_reversed_times(self):
        with self.assertRaises(ValueError):
            plan({**BASE, "mode": "magic"}, now=NOW)
        with self.assertRaises(ValueError):
            plan({**BASE, "deadline": "2026-12-20T05:00:00+05:30"}, now=NOW)

    def test_rejects_long_distance(self):
        with self.assertRaises(ValueError):
            plan({**BASE, "destination": {"lat": 19.07, "lon": 72.88}}, now=NOW)

    def test_live_rejects_far_future(self):
        with self.assertRaises(ValueError):
            plan({**BASE, "mode": "live", "earliest": "2027-01-15T06:00:00+05:30",
                  "deadline": "2027-01-15T11:00:00+05:30", "usual_departure": None}, now=NOW)

    def test_reports_runtime_and_cache(self):
        r = plan(dict(BASE), now=NOW)
        self.assertIn("cache", r["freshness"])
        self.assertIsInstance(r["compute_ms"], int)


if __name__ == "__main__":
    unittest.main()
