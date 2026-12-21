import tempfile
import unittest

try:
    from .time_frequency_counterfactual_audit import run_audit
except ImportError:
    from time_frequency_counterfactual_audit import run_audit


class TimeFrequencyCounterfactualAuditTests(unittest.TestCase):
    def test_matched_counterfactual_report_is_aggregate_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, seeds=4, seed_offset=10000)
        self.assertEqual(report["scene_count"], 24)
        self.assertEqual(report["seeds_per_condition"], 4)
        self.assertEqual(set(report["conditions"]), {
            "single_frequency_panned", "two_stationary_spectrally_separated",
            "two_stationary_spectrally_overlapping", "two_stationary_same_pan",
            "single_moving_source", "one_moving_one_static",
        })
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_features_retained"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        for row in report["conditions"].values():
            self.assertEqual(row["scene_count"], 4)
            self.assertGreaterEqual(row["valid_frame_fraction"], 0.0)
            self.assertLessEqual(row["valid_frame_fraction"], 1.0)
            self.assertIsNotNone(row["median_interframe_coherence"])
            self.assertGreaterEqual(row["median_interframe_coherence"], 0.0)
            self.assertLessEqual(row["median_interframe_coherence"], 1.0)

    def test_rejects_too_few_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, seeds=3)


if __name__ == "__main__":
    unittest.main()
