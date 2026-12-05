import unittest

from metrics import calculate_kpis, safe_ratio
from database import get_campaign_metrics


class TestMetrics(unittest.TestCase):

    def test_zero_denominator(self):
        self.assertIsNone(safe_ratio(100, 0))

    def test_zero_activity(self):

        result = calculate_kpis({
            "impressions": 0,
            "clicks": 0,
            "conversions": 0,
            "spend_usd": 0
        })

        self.assertTrue(
            all(value is None for value in result.values())
        )

    def test_c101_anomaly(self):

        data = get_campaign_metrics("C101")
        kpis = data["derived_kpis"]

        self.assertEqual(
            kpis["baseline"]["cpa_usd"], 10.0
        )

        self.assertAlmostEqual(
            kpis["current"]["cpa_usd"],
            16.6667,
            places=4
        )

        self.assertEqual(
            kpis["current"]["conversion_rate_percent"],
            6.0
        )

    def test_c102_healthy(self):

        data = get_campaign_metrics("C102")
        kpis = data["derived_kpis"]

        self.assertLess(
            kpis["current"]["cpa_usd"],
            kpis["baseline"]["cpa_usd"]
        )

        self.assertEqual(
            kpis["current"]["ctr_percent"], 2.0
        )

    def test_c103_stable_efficiency(self):

        data = get_campaign_metrics("C103")
        kpis = data["derived_kpis"]

        self.assertEqual(
            kpis["baseline"],
            kpis["current"]
        )

    def test_unknown_campaign(self):

        data = get_campaign_metrics("C999")

        self.assertIn("error", data)


if __name__ == "__main__":
    unittest.main()