import tempfile
import unittest
from pathlib import Path

from .paired_envelope_estimator_audit import run_paired_estimator_audit


class PairedEnvelopeEstimatorAuditTests(unittest.TestCase):
    def test_frozen_model_uses_flat_train_and_reports_paired_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_paired_estimator_audit(
                Path(tmp) / "audio", scenes_per_kind=8, seed=71129
            )
        self.assertEqual(report["training"]["flat_scene_count"], 12)
        self.assertEqual(report["training"]["validation_flat_scene_count"], 3)
        self.assertEqual(report["profile_metrics"]["flat"]["test_scene_count"], 9)
        self.assertIn("mild_decay", report["paired_absolute_error_deltas"])
        self.assertIn("moderate_decay", report["paired_absolute_error_deltas"])
        self.assertIn("front_decay", report["paired_absolute_error_deltas"])
        self.assertIn("strong_decay", report["paired_absolute_error_deltas"])
        self.assertIn("late_ramp", report["paired_absolute_error_deltas"])
        self.assertFalse(report["training"]["human_gold_present"])
        self.assertEqual(report["audio_retention"], "runtime-only; aggregate report only")
        self.assertIn(
            "valid_window_fraction",
            report["profile_metrics"]["front_decay"]["error_support_associations"],
        )
        self.assertIn(
            "longest_invalid_run_windows",
            report["profile_metrics"]["front_decay"]["by_source_kind"]["harmonic"]["error_support_associations"],
        )
        # The strong-decay stress case must not produce numerically explosive
        # renderer-setting predictions from an audio-derived feature outlier.
        self.assertLess(
            report["profile_metrics"]["strong_decay"]["movement_metrics"]["mae"],
            1.0,
        )
        self.assertNotIn("scene_predictions", report)
        for profile in ("flat", "front_decay", "late_ramp"):
            row = report["profile_metrics"][profile]
            self.assertEqual(
                row["scored_count"] + row["abstention_count"],
                row["test_scene_count"],
            )

    def test_rejects_too_small_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_paired_estimator_audit(tmp, scenes_per_kind=7)


if __name__ == "__main__":
    unittest.main()
