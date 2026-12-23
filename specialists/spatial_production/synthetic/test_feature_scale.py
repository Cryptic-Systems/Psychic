import unittest

from .feature_scale import summarize_paired_feature_effect


class FeatureScaleTests(unittest.TestCase):
    def test_reports_native_and_baseline_scaled_paired_effect(self):
        result = summarize_paired_feature_effect(
            [0.0, 1.0, 2.0, 3.0, 4.0],
            [0.0, 1.5, 2.5, 3.5, 4.5],
        )
        self.assertEqual(result["paired_count"], 5)
        self.assertEqual(result["baseline_median"], 2.0)
        self.assertEqual(result["baseline_mad"], 1.0)
        self.assertEqual(result["median_absolute_delta"], 0.5)
        self.assertAlmostEqual(
            result["normalized_median_absolute_delta"],
            0.5 / 1.4826,
        )
        # Linear interpolation at the 10th percentile lies 40% of the way
        # from the minimum delta (0.0) to the next delta (0.5).
        self.assertAlmostEqual(result["delta_p10"], 0.2)
        self.assertEqual(result["delta_p90"], 0.5)

    def test_zero_baseline_spread_has_no_invented_normalized_effect(self):
        result = summarize_paired_feature_effect([2.0] * 4, [2.0, 2.1, 2.2, 2.3])
        self.assertEqual(result["baseline_robust_scale"], 0.0)
        self.assertIsNone(result["normalized_median_absolute_delta"])
        self.assertGreater(result["median_absolute_delta"], 0.0)

    def test_rejects_unpaired_or_non_finite_values(self):
        with self.assertRaises(ValueError):
            summarize_paired_feature_effect([1.0], [])
        with self.assertRaises(ValueError):
            summarize_paired_feature_effect([1.0], [float("nan")])
        with self.assertRaises(ValueError):
            summarize_paired_feature_effect([True], [1.0])


if __name__ == "__main__":
    unittest.main()
