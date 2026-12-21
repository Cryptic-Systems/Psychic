import tempfile
import unittest

from .source_dominance_counterfactual_audit import run_audit


class SourceDominanceCounterfactualAuditTests(unittest.TestCase):
    def test_matched_movement_and_dominance_report_is_aggregate_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, seeds=6, seed_offset=9000)
        self.assertEqual(report["scene_count"], 30)
        self.assertEqual(report["seeds_per_condition"], 6)
        self.assertEqual(len(report["conditions"]), 5)
        self.assertEqual(
            report["paired_comparisons"]["single_moving_same_modulation_minus_single_stationary_modulated"]["paired_scene_count"],
            6,
        )
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_trajectories_retained"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        for row in report["conditions"].values():
            self.assertEqual(row["scene_count"], 6)
            self.assertGreaterEqual(row["valid_frame_fraction"], 0.0)
            self.assertLessEqual(row["valid_frame_fraction"], 1.0)
            self.assertGreaterEqual(row["supported_band_count"], 1)

    def test_rejects_too_few_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, seeds=5)


if __name__ == "__main__":
    unittest.main()
