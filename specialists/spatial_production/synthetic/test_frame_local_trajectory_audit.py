import tempfile
import unittest

from .frame_local_trajectory_audit import run_audit


class FrameLocalTrajectoryAuditTests(unittest.TestCase):
    def test_reports_frame_local_cross_band_diagnostics_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, seeds=6, seed_offset=12000)
        self.assertEqual(report["scene_count"], 30)
        self.assertEqual(report["seeds_per_condition"], 6)
        self.assertEqual(len(report["conditions"]), 6)
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_trajectories_retained"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        self.assertIn("two_stationary_broadband_independent_envelopes", report["conditions"])
        self.assertIn("one_moving_one_static_broadband", report["conditions"])
        for row in report["conditions"].values():
            self.assertEqual(row["scene_count"], 6)
            self.assertGreaterEqual(row["valid_frame_fraction"], 0.0)
            self.assertLessEqual(row["valid_frame_fraction"], 1.0)
            self.assertGreaterEqual(row["usable_transition_count"], 0)
            agreement = row["median_cross_band_delta_sign_agreement"]
            if agreement is not None:
                self.assertGreaterEqual(agreement, 0.0)
                self.assertLessEqual(agreement, 1.0)

    def test_rejects_too_few_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, seeds=5)


if __name__ == "__main__":
    unittest.main()
