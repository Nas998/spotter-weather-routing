"""
Regression tests for two Open-Meteo integration pitfalls:
  - snowfall is in inches when precipitation_unit=inch (do NOT divide by 2.54)
  - `precipitation` double-counts melted snow; use `rain` for the rain field

Tests mock the hourly block Open-Meteo would return, so the parser logic is
exercised without any network.
"""

from unittest.mock import patch

from django.test import SimpleTestCase

from weather.utils.services import fetch_forecast
from weather.utils.functions import checkpoint_risk


def _fake_hourly(times, winds, rains, snows, temps, showers=None):
    body = {
        "hourly": {
            "time": times,
            "wind_speed_10m": winds,
            "rain": rains,
            "snowfall": snows,
            "temperature_2m": temps,
        }
    }
    if showers is not None:
        body["hourly"]["showers"] = showers
    return body


class _FakeResp:
    def __init__(self, body):
        self._body = body
    def raise_for_status(self):
        pass
    def json(self):
        return self._body


class SnowUnitTests(SimpleTestCase):
    def test_snow_value_from_openmeteo_is_trusted_as_inches(self):
        body = _fake_hourly(
            times=["2026-12-28T08:00"],
            winds=[10.0], rains=[0.0], snows=[1.598], temps=[20.0],
        )
        with patch("weather.utils.services.requests.get",
                   return_value=_FakeResp(body)):
            fc = fetch_forecast(39.5, -119.8)

        obs = fc["2026-12-28T08:00Z"]
        # No hidden cm->in conversion: value must round-trip exactly.
        self.assertAlmostEqual(obs["snow_in_hr"], 1.598, places=3)
        # 1.598 in/hr sits in the High bracket (1.0-2.0). A buggy
        # double-conversion would produce 0.629 which is Moderate (0.5-1.0).
        self.assertEqual(checkpoint_risk(obs, load_lb=20_000), "High")

    def test_classify_snow_brackets_hold(self):
        from weather.utils.functions import classify_snow
        self.assertEqual(classify_snow(0.629), "Moderate")
        self.assertEqual(classify_snow(1.598), "High")


class RainFieldTests(SimpleTestCase):
    def test_rain_field_is_returned_separately_from_snow(self):
        # Snow-only hour: Open-Meteo sends rain=0, snowfall=1.2. Parser must
        # put snow in snow_in_hr and NOT inflate rain_in_hr.
        body = _fake_hourly(
            times=["2026-12-28T08:00"],
            winds=[10.0], rains=[0.0], snows=[1.2], temps=[22.0],
        )
        with patch("weather.utils.services.requests.get",
                   return_value=_FakeResp(body)):
            fc = fetch_forecast(39.5, -119.8)

        obs = fc["2026-12-28T08:00Z"]
        self.assertEqual(obs["rain_in_hr"], 0.0)
        self.assertAlmostEqual(obs["snow_in_hr"], 1.2, places=3)

    def test_showers_are_added_to_rain(self):
        # Open-Meteo reports convective / thunderstorm rain under `showers`
        # separately from steady `rain`. rain_in_hr must be the sum so a
        # storm hour isn't under-counted.
        body = _fake_hourly(
            times=["2026-12-28T08:00"],
            winds=[10.0], rains=[0.2], snows=[0.0], temps=[60.0],
            showers=[0.4],
        )
        with patch("weather.utils.services.requests.get",
                   return_value=_FakeResp(body)):
            fc = fetch_forecast(39.5, -119.8)

        obs = fc["2026-12-28T08:00Z"]
        self.assertAlmostEqual(obs["rain_in_hr"], 0.6, places=3)
        self.assertEqual(obs["snow_in_hr"], 0.0)


class HorizonHandlingTests(SimpleTestCase):
    def test_sample_at_returns_none_past_horizon(self):
        from datetime import datetime, timezone
        from weather.utils.services import sample_at

        fc = {
            "2026-12-28T08:00Z": {"wind_mph": 5, "rain_in_hr": 0, "snow_in_hr": 0, "temp_f": 30},
            "2026-12-28T09:00Z": {"wind_mph": 5, "rain_in_hr": 0, "snow_in_hr": 0, "temp_f": 30},
        }

        in_window = datetime(2026, 12, 28, 8, 30, tzinfo=timezone.utc)
        self.assertIsNotNone(sample_at(fc, in_window))

        past_horizon = datetime(2027, 2, 1, 8, 0, tzinfo=timezone.utc)
        self.assertIsNone(sample_at(fc, past_horizon))

    def test_empty_forecast_returns_none(self):
        from datetime import datetime, timezone
        from weather.utils.services import sample_at
        self.assertIsNone(sample_at({}, datetime(2026, 12, 28, tzinfo=timezone.utc)))
