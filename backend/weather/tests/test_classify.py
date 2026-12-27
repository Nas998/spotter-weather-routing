"""
Unit tests for the risk engine. These never hit the network; they prove the
engine behaves exactly as the brief specifies at every bracket boundary.
"""

from django.test import SimpleTestCase

from weather.utils.functions import (
    classify_wind,
    classify_rain,
    classify_snow,
    apply_load_rules,
    checkpoint_risk,
    worst_of,
    pick_sample_interval_mi,
)


class WindBracketTests(SimpleTestCase):
    def test_low_upper_boundary(self):
        # Low = <25 mph, so 24.99 is Low and 25 is Moderate
        self.assertEqual(classify_wind(0), "Low")
        self.assertEqual(classify_wind(24.99), "Low")

    def test_moderate_boundary(self):
        self.assertEqual(classify_wind(25), "Moderate")
        self.assertEqual(classify_wind(34.99), "Moderate")

    def test_high_boundary(self):
        self.assertEqual(classify_wind(35), "High")
        self.assertEqual(classify_wind(44.99), "High")

    def test_severe_boundary(self):
        self.assertEqual(classify_wind(45), "Severe")
        self.assertEqual(classify_wind(54.99), "Severe")

    def test_no_travel_boundary(self):
        self.assertEqual(classify_wind(55), "NoTravel")
        self.assertEqual(classify_wind(120), "NoTravel")


class RainBracketTests(SimpleTestCase):
    def test_boundaries(self):
        self.assertEqual(classify_rain(0), "Low")
        self.assertEqual(classify_rain(0.0999), "Low")
        self.assertEqual(classify_rain(0.10), "Moderate")
        self.assertEqual(classify_rain(0.2499), "Moderate")
        self.assertEqual(classify_rain(0.25), "High")
        self.assertEqual(classify_rain(0.4999), "High")
        self.assertEqual(classify_rain(0.50), "Severe")
        self.assertEqual(classify_rain(0.9999), "Severe")
        # NoTravel starts strictly ABOVE 1.00 in/hr — exactly 1.00 is still Severe.
        self.assertEqual(classify_rain(1.00), "Severe")
        self.assertEqual(classify_rain(1.0001), "NoTravel")
        self.assertEqual(classify_rain(5), "NoTravel")


class SnowBracketTests(SimpleTestCase):
    def test_boundaries(self):
        self.assertEqual(classify_snow(0), "Low")
        self.assertEqual(classify_snow(0.4999), "Low")
        self.assertEqual(classify_snow(0.5), "Moderate")
        self.assertEqual(classify_snow(0.9999), "Moderate")
        self.assertEqual(classify_snow(1.0), "High")
        self.assertEqual(classify_snow(1.9999), "High")
        self.assertEqual(classify_snow(2.0), "Severe")
        self.assertEqual(classify_snow(2.9999), "Severe")
        # NoTravel starts strictly ABOVE 3.0 in/hr — exactly 3.0 is still Severe.
        self.assertEqual(classify_snow(3.0), "Severe")
        self.assertEqual(classify_snow(3.0001), "NoTravel")


class WorstOfTests(SimpleTestCase):
    def test_takes_highest_severity(self):
        self.assertEqual(worst_of("Low", "Moderate", "High"), "High")
        self.assertEqual(worst_of("Severe", "Low"), "Severe")
        self.assertEqual(worst_of("NoTravel", "Severe"), "NoTravel")

    def test_single_value(self):
        self.assertEqual(worst_of("Moderate"), "Moderate")


class LoadRulesTests(SimpleTestCase):
    def test_55_mph_always_no_travel(self):
        # Regardless of load weight, wind >= 55 forces NoTravel
        for load in (0, 10_000, 30_001, 40_001, 999_999):
            self.assertEqual(apply_load_rules(60, "Low", load), "NoTravel")
            self.assertEqual(apply_load_rules(55, "Low", load), "NoTravel")

    def test_45_to_54_heavy_load_no_travel(self):
        # >30k lb in 45-54 mph band -> NoTravel
        self.assertEqual(apply_load_rules(45, "Severe", 30_001), "NoTravel")
        self.assertEqual(apply_load_rules(54, "Severe", 100_000), "NoTravel")

    def test_45_to_54_light_load_passes_through(self):
        # <=30k lb at 45-54 mph: no promotion from load rule,
        # base_tier (Severe from the wind bracket itself) stands.
        self.assertEqual(apply_load_rules(50, "Severe", 30_000), "Severe")
        self.assertEqual(apply_load_rules(50, "Severe", 1_000), "Severe")

    def test_35_to_44_very_heavy_load_floors_at_severe(self):
        # >40k lb in 35-44 mph band -> at least Severe
        self.assertEqual(apply_load_rules(35, "High", 40_001), "Severe")
        self.assertEqual(apply_load_rules(44, "Low", 50_000), "Severe")

    def test_35_to_44_very_heavy_but_tier_already_higher(self):
        # If base tier is already worse than Severe (i.e. NoTravel), keep it
        self.assertEqual(apply_load_rules(40, "NoTravel", 50_000), "NoTravel")

    def test_35_to_44_normal_load_no_promotion(self):
        self.assertEqual(apply_load_rules(40, "High", 40_000), "High")
        self.assertEqual(apply_load_rules(40, "Moderate", 10_000), "Moderate")

    def test_below_35_mph_load_irrelevant(self):
        self.assertEqual(apply_load_rules(30, "Moderate", 50_000), "Moderate")
        self.assertEqual(apply_load_rules(0, "Low", 100_000), "Low")


class CheckpointRiskTests(SimpleTestCase):
    def test_clear_conditions_low(self):
        w = {"wind_mph": 10, "rain_in_hr": 0.0, "snow_in_hr": 0.0}
        self.assertEqual(checkpoint_risk(w, 20_000), "Low")

    def test_rain_dominates(self):
        # Wind Low, snow Low, rain High -> overall High
        w = {"wind_mph": 10, "rain_in_hr": 0.3, "snow_in_hr": 0.0}
        self.assertEqual(checkpoint_risk(w, 20_000), "High")

    def test_snow_dominates(self):
        w = {"wind_mph": 10, "rain_in_hr": 0.0, "snow_in_hr": 2.5}
        self.assertEqual(checkpoint_risk(w, 20_000), "Severe")

    def test_load_rule_promotes(self):
        # Wind 40 mph (High), 45k lb load -> Severe via load rule
        w = {"wind_mph": 40, "rain_in_hr": 0.0, "snow_in_hr": 0.0}
        self.assertEqual(checkpoint_risk(w, 45_000), "Severe")

    def test_load_rule_cannot_downgrade(self):
        # Base is already Severe (snow 2.5), load rule returns worst-of
        w = {"wind_mph": 40, "rain_in_hr": 0.0, "snow_in_hr": 2.5}
        self.assertEqual(checkpoint_risk(w, 45_000), "Severe")

    def test_missing_fields_default_to_zero(self):
        self.assertEqual(checkpoint_risk({}, 10_000), "Low")
        self.assertEqual(checkpoint_risk({"wind_mph": None}, 10_000), "Low")

    def test_idempotent(self):
        w = {"wind_mph": 36, "rain_in_hr": 0.4, "snow_in_hr": 1.5}
        a = checkpoint_risk(w, 42_000)
        b = checkpoint_risk(w, 42_000)
        self.assertEqual(a, b)


class LoadRuleExactBoundariesTests(SimpleTestCase):
    """Exact-value coverage at every load-rule boundary. We can't observe
    these firing in the UI without a stormy forecast, so lock them down here.
    """

    def test_34_mph_is_below_band_load_irrelevant(self):
        # 34 is below 35 — load rule can't promote anything.
        self.assertEqual(apply_load_rules(34, "Low", 50_000), "Low")
        self.assertEqual(apply_load_rules(34, "Moderate", 100_000), "Moderate")

    def test_35_mph_enters_35_44_band(self):
        # Exactly 35 mph: 35-44 band. >40k lb -> Severe floor.
        self.assertEqual(apply_load_rules(35, "Low", 40_001), "Severe")
        # 40,000 lb (not strictly > 40k): no promotion.
        self.assertEqual(apply_load_rules(35, "Low", 40_000), "Low")

    def test_44_vs_45_mph_crosses_bands(self):
        # 44 mph: still 35-44 band; >40k -> Severe.
        self.assertEqual(apply_load_rules(44, "Low", 40_001), "Severe")
        # 44 mph with 30k lb: neither band's rule triggers.
        self.assertEqual(apply_load_rules(44, "Low", 30_000), "Low")
        # 45 mph: new 45-54 band. >30k -> NoTravel.
        self.assertEqual(apply_load_rules(45, "Low", 30_001), "NoTravel")
        # 45 mph with exactly 30k (not strictly > 30k): no NT promotion.
        self.assertEqual(apply_load_rules(45, "Low", 30_000), "Low")

    def test_54_vs_55_mph_wind_bracket_takes_over(self):
        # 54 mph: 45-54 band, >30k -> NoTravel via load rule.
        self.assertEqual(apply_load_rules(54, "Low", 30_001), "NoTravel")
        # 55 mph: classify_wind already returns NoTravel, apply_load_rules
        # preserves it regardless of weight.
        self.assertEqual(apply_load_rules(55, "NoTravel", 0), "NoTravel")
        self.assertEqual(apply_load_rules(55, "NoTravel", 99_999), "NoTravel")

    def test_30k_vs_30k_plus_one_in_45_54_band(self):
        self.assertEqual(apply_load_rules(50, "Low", 30_000), "Low")
        self.assertEqual(apply_load_rules(50, "Low", 30_001), "NoTravel")

    def test_40k_vs_40k_plus_one_in_35_44_band(self):
        self.assertEqual(apply_load_rules(40, "Low", 40_000), "Low")
        self.assertEqual(apply_load_rules(40, "Low", 40_001), "Severe")

    def test_40k_plus_one_in_35_44_doesnt_leak_to_45_54_rule(self):
        # A heavy load in the lower wind band still floors at Severe, not
        # NoTravel — the NT rule belongs to the higher wind band.
        self.assertEqual(apply_load_rules(44, "Low", 40_001), "Severe")
        self.assertEqual(apply_load_rules(44, "Low", 99_999), "Severe")


class SampleIntervalTests(SimpleTestCase):
    def test_short_route_uses_10mi(self):
        self.assertEqual(pick_sample_interval_mi(50), 10)
        self.assertEqual(pick_sample_interval_mi(149.9), 10)

    def test_medium_route_uses_25mi(self):
        self.assertEqual(pick_sample_interval_mi(150), 25)
        self.assertEqual(pick_sample_interval_mi(400), 25)
        self.assertEqual(pick_sample_interval_mi(600), 25)

    def test_long_route_uses_50mi(self):
        self.assertEqual(pick_sample_interval_mi(600.1), 50)
        self.assertEqual(pick_sample_interval_mi(2500), 50)
