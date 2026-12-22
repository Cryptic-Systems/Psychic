import tempfile
import unittest

from .frame_local_adversarial_stress import run_stress_audit


class FrameLocalAdversarialStressTests(unittest.TestCase):
    def test_stress_audit_reports_distributions_without_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_stress_audit(tmp, seeds=6, seed_offset=31000)
        self.assertEqual(report["scene_count"], 42)
        self.assertEqual(report["seeds_per_condition"], 6)
        self.assertEqual(len(report["conditions"]), 7)
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_metrics_retained"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        self.assertIn("not explicitly controlled", report["source_correlation_control"])
        for condition in report["conditions"].values():
            self.assertEqual(condition["scene_count"], 6)
            for metric in condition.values():
                if isinstance(metric, dict) and "p10" in metric:
                    self.assertLessEqual(metric["n"], 6)
                    if metric["p10"] is not None:
                        self.assertLessEqual(metric["p10"], metric["p50"])
                        self.assertLessEqual(metric["p50"], metric["p90"])

    def test_rejects_too_few_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_stress_audit(tmp, seeds=5)


if __name__ == "__main__":
    unittest.main()
