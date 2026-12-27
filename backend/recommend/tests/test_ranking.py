from django.test import SimpleTestCase

from recommend.utils.functions import summarize, rank


def _cp(mile, risk):
    return {"mile_marker": mile, "risk": risk}


class SummarizeTests(SimpleTestCase):
    def test_single_checkpoint_covers_entire_route(self):
        s = summarize([_cp(0, "Low")], total_mi=100)
        self.assertEqual(s["low_miles"], 100.0)
        self.assertEqual(s["severe_miles"], 0.0)
        self.assertEqual(s["unknown_miles"], 0.0)
        self.assertFalse(s["no_go"])

    def test_segments_bucketed_by_endpoint_tier(self):
        # 0-25 Low, 25-50 Moderate, 50-100 High → total 100 mi
        cps = [_cp(0, "Low"), _cp(25, "Moderate"), _cp(50, "High")]
        s = summarize(cps, total_mi=100)
        self.assertEqual(s["low_miles"], 25.0)
        self.assertEqual(s["moderate_miles"], 25.0)
        self.assertEqual(s["high_miles"], 50.0)

    def test_no_travel_flags_no_go(self):
        cps = [_cp(0, "Low"), _cp(50, "NoTravel")]
        s = summarize(cps, total_mi=100)
        self.assertTrue(s["no_go"])
        self.assertEqual(s["no_travel_miles"], 50.0)

    def test_weighted_avg_uses_segment_miles(self):
        # One big bad segment, one small clean one:
        # 0-90 High (score 2), 90-100 Low (score 0) → avg = (2*90 + 0*10)/100 = 1.8
        cps = [_cp(0, "High"), _cp(90, "Low")]
        s = summarize(cps, total_mi=100)
        self.assertAlmostEqual(s["avg_risk_score"], 1.8, places=2)

    def test_weighted_avg_is_not_the_unweighted_mean(self):
        # Unweighted mean would be 1.0; weighted should differ because
        # Low owns 90 mi and High owns 10 mi.
        cps = [_cp(0, "Low"), _cp(90, "High")]
        s = summarize(cps, total_mi=100)
        # (0*90 + 2*10) / 100 = 0.2
        self.assertAlmostEqual(s["avg_risk_score"], 0.2, places=2)

    def test_unknown_checkpoints_excluded_from_avg(self):
        # 0-50 Low (score 0), 50-100 Unknown (not scored) → avg over 50 mi = 0
        cps = [_cp(0, "Low"), _cp(50, "Unknown")]
        s = summarize(cps, total_mi=100)
        self.assertAlmostEqual(s["avg_risk_score"], 0.0, places=2)
        self.assertEqual(s["unknown_miles"], 50.0)


def _route(rid, severe, high, avg, hr, no_go=False, no_travel_miles=0):
    return {
        "id": rid, "duration_hr": hr,
        "summary": {
            "severe_miles": severe, "high_miles": high,
            "avg_risk_score": avg, "no_go": no_go,
            "low_miles": 0, "moderate_miles": 0,
            "no_travel_miles": no_travel_miles,
            "unknown_miles": 0,
        },
    }


class RankTests(SimpleTestCase):
    def test_fewest_severe_miles_wins(self):
        a = _route("A", severe=100, high=0, avg=1.0, hr=10)
        b = _route("B", severe=20,  high=200, avg=2.5, hr=12)
        rec_id, reason, _ = rank([a, b])
        self.assertEqual(rec_id, "B")
        self.assertIn("Severe", reason)

    def test_severe_tie_broken_by_high(self):
        a = _route("A", severe=10, high=200, avg=1.2, hr=10)
        b = _route("B", severe=10, high=40,  avg=1.9, hr=14)
        rec_id, _, _ = rank([a, b])
        self.assertEqual(rec_id, "B")

    def test_severe_and_high_tie_broken_by_avg_risk(self):
        a = _route("A", severe=0, high=0, avg=0.9, hr=15)
        b = _route("B", severe=0, high=0, avg=0.3, hr=16)
        rec_id, reason, _ = rank([a, b])
        self.assertEqual(rec_id, "B")
        self.assertIn("average risk", reason)

    def test_reno_sacramento_shape_picks_on_avg_risk(self):
        # Short route A has higher avg risk than long route B. The lex
        # ranking (severe tied, high tied, B lower avg) picks B even though
        # A is shorter. Reason must say "lowest ... average risk", NOT
        # "shortest driving time".
        short = _route("A", severe=0, high=0, avg=1.5, hr=2.55)  # 2h 33m
        long_ = _route("B", severe=0, high=0, avg=0.4, hr=3.32)  # 3h 19m
        rec_id, reason, _ = rank([short, long_])
        self.assertEqual(rec_id, "B")
        self.assertIn("average risk", reason)

    def test_all_else_equal_shortest_duration_wins(self):
        a = _route("A", severe=0, high=0, avg=0.0, hr=15)
        b = _route("B", severe=0, high=0, avg=0.0, hr=12)
        rec_id, reason, _ = rank([a, b])
        self.assertEqual(rec_id, "B")
        self.assertIn("driving time", reason)

    def test_no_go_routes_sink_to_bottom(self):
        a = _route("A", severe=0, high=0, avg=0.1, hr=10, no_go=True)
        b = _route("B", severe=100, high=400, avg=3.0, hr=20, no_go=False)
        rec_id, _, order = rank([a, b])
        self.assertEqual(rec_id, "B")
        self.assertEqual(order[-1]["id"], "A")

    def test_all_no_go_still_returns_a_choice(self):
        a = _route("A", severe=100, high=0, avg=3.5, hr=10, no_go=True)
        b = _route("B", severe=50,  high=0, avg=3.5, hr=11, no_go=True)
        rec_id, reason, _ = rank([a, b])
        self.assertEqual(rec_id, "B")   # fewer severe miles
        self.assertIn("No-Travel", reason)

    def test_empty_input(self):
        rec_id, reason, order = rank([])
        self.assertIsNone(rec_id)
        self.assertEqual(order, [])

    def test_reason_compares_winner_to_runner_up_not_third_route(self):
        # Winner A and runner-up B both have 0 High miles, so the tiebreaker
        # between them is avg_risk_score. A third route C has 25 High miles.
        # The reason text must name the rule where winner and runner-up
        # actually differ (avg_risk_score), NOT the rule where winner
        # happens to beat the third route.
        a = _route("A", severe=0, high=0, avg=0.17, hr=2.6)
        b = _route("B", severe=0, high=0, avg=0.28, hr=2.4)
        c = _route("C", severe=0, high=25, avg=1.5, hr=3.1)
        rec_id, reason, _ = rank([a, b, c])
        self.assertEqual(rec_id, "A")
        self.assertIn("average risk", reason)
        self.assertNotIn("High", reason)

    def test_fewest_no_travel_miles_breaks_tie_among_no_go_routes(self):
        # Both no_go. A has 300 NoTravel miles, B has 10. B must win even
        # though it has more Severe miles — NoTravel-miles is slot 2 in the
        # lex key, above Severe miles.
        a = _route("A", severe=0,   high=0, avg=3.0, hr=10,
                   no_go=True, no_travel_miles=300)
        b = _route("B", severe=200, high=0, avg=3.0, hr=12,
                   no_go=True, no_travel_miles=10)
        rec_id, reason, _ = rank([a, b])
        self.assertEqual(rec_id, "B")
        self.assertIn("No-Travel", reason)

    def test_reason_says_avoids_no_travel_when_only_runner_up_has_it(self):
        # Winner A has 0 NoTravel miles; runner-up B does. Reason text must
        # name that difference, not fall through to a Severe/High compare.
        a = _route("A", severe=10, high=0, avg=0.5, hr=10,
                   no_go=False, no_travel_miles=0)
        b = _route("B", severe=0,  high=0, avg=0.3, hr=9,
                   no_go=True,  no_travel_miles=25)
        rec_id, reason, _ = rank([a, b])
        self.assertEqual(rec_id, "A")
        self.assertIn("Avoids No-Travel", reason)

    def test_no_forecast_reason_when_every_route_mostly_unknown(self):
        # Trip entirely past the 48h forecast horizon: every route's miles
        # are in the Unknown bucket. Reason text must not claim a "tie on
        # every risk measure" — it should say there's no forecast.
        def unk(rid, hr):
            return {
                "id": rid, "duration_hr": hr,
                "summary": {
                    "severe_miles": 0.0, "high_miles": 0.0,
                    "avg_risk_score": 0.0, "no_go": False,
                    "low_miles": 0.0, "moderate_miles": 0.0,
                    "no_travel_miles": 0.0, "unknown_miles": 500.0,
                },
            }
        rec_id, reason, _ = rank([unk("A", 12), unk("B", 10), unk("C", 11)])
        self.assertEqual(rec_id, "B")   # tied on all risk, fastest wins
        self.assertIn("No forecast", reason)
