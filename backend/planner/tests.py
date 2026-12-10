from django.test import SimpleTestCase

from . import planning, risk, routing


class RiskTests(SimpleTestCase):
    def level(self, wind=0, rain=0, snow=0, load=10000):
        return risk.classify(wind, rain, snow, load)["level"]

    def test_wind_bands(self):
        self.assertEqual([self.level(w) for w in (10, 25, 35, 45, 55)], [0, 1, 2, 3, 4])

    def test_rain_bands(self):
        values = (0.09, 0.10, 0.25, 0.5, 1.0, 1.01)
        self.assertEqual([self.level(rain=v) for v in values], [0, 1, 2, 3, 3, 4])

    def test_snow_bands(self):
        values = (0.49, 0.5, 1.0, 2.0, 3.0, 3.01)
        self.assertEqual([self.level(snow=v) for v in values], [0, 1, 2, 3, 3, 4])

    def test_load_rules(self):
        self.assertEqual(self.level(wind=55, load=0), 4)
        self.assertEqual(self.level(wind=50, load=31000), 4)
        self.assertEqual(self.level(wind=50, load=30000), 3)
        self.assertEqual(self.level(wind=40, load=41000), 3)
        self.assertEqual(self.level(wind=40, load=40000), 2)

    def test_worst_condition_wins(self):
        self.assertEqual(self.level(wind=26, rain=0.6, snow=0.1), 3)


class GeometryTests(SimpleTestCase):
    def test_checkpoint_miles(self):
        self.assertEqual(planning.checkpoint_miles(60, 25), [0.0, 25.0, 50.0, 60.0])
        self.assertEqual(planning.checkpoint_miles(25, 25), [0.0, 25.0])

    def test_point_at_interpolates(self):
        coords = [(0.0, 0.0), (0.0, 1.0), (0.0, 2.0)]
        cum = routing.cumulative(coords)
        lat, lon = routing.point_at(coords, cum, cum[1] / 2)
        self.assertAlmostEqual(lon, 0.5, places=3)
        self.assertEqual(routing.point_at(coords, cum, cum[-1] + 5), coords[-1])


class RankingTests(SimpleTestCase):
    def route(self, nt, sev, high, avg, dur):
        return {
            "stats": {"no_travel_miles": nt, "severe_miles": sev, "high_miles": high, "avg_risk": avg},
            "duration_s": dur,
        }

    def test_priority_order(self):
        routes = [
            self.route(0, 50, 0, 0.1, 1000),
            self.route(0, 0, 200, 1.5, 9000),
            self.route(0, 0, 100, 1.2, 5000),
        ]
        best, _ = planning.rank(routes)
        self.assertEqual(best, 2)
        self.assertEqual([r["rank"] for r in routes], [3, 2, 1])

    def test_time_breaks_ties(self):
        routes = [self.route(0, 0, 0, 0.5, 5000), self.route(0, 0, 0, 0.5, 4000)]
        best, _ = planning.rank(routes)
        self.assertEqual(best, 1)

    def test_no_travel_dominates(self):
        routes = [self.route(25, 0, 0, 0, 100), self.route(0, 100, 0, 3, 99999)]
        best, _ = planning.rank(routes)
        self.assertEqual(best, 1)
