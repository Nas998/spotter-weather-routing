"""
Serializer-level validation for /api/recommend/. These tests don't hit the
network — they just exercise RecommendRequestSerializer directly.
"""

from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from recommend.serializers import RecommendRequestSerializer


def _payload(**overrides):
    base = {
        "origin": "Chicago, IL",
        "destination": "Denver, CO",
        "departure_at": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        "load_lb": 35000,
    }
    base.update(overrides)
    return base


class DeparturePastDateTests(SimpleTestCase):
    def test_future_departure_accepted(self):
        s = RecommendRequestSerializer(data=_payload())
        self.assertTrue(s.is_valid(), msg=s.errors)

    def test_default_departure_within_grace_accepted(self):
        # Default UI departure is "next hour"; tiny clock drift shouldn't
        # trip the past-date check.
        s = RecommendRequestSerializer(data=_payload(
            departure_at=(datetime.now(timezone.utc) - timedelta(minutes=3)).isoformat(),
        ))
        self.assertTrue(s.is_valid(), msg=s.errors)

    def test_past_departure_rejected(self):
        s = RecommendRequestSerializer(data=_payload(
            departure_at=(datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
        ))
        self.assertFalse(s.is_valid())
        self.assertIn("departure_at", s.errors)
        self.assertIn("past", str(s.errors["departure_at"][0]).lower())
