import tempfile
import unittest

from .source_correlation_counterfactual_audit import run_correlation_audit


class SourceCorrelationCounterfactualTests(unittest.TestCase):
    def test_audit_reports_matched_correlation_conditions(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_correlation_audit(tmp, seeds=6, seed_offset=42000)
        self.assertEqual(report["scene_count"], 42)
        self.assertEqual(len(report["conditions"]), 7)
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_metrics_retained"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        for name, condition in report["conditions"].items():
            self.assertEqual(condition["scene_count"], 6)
            self.assertEqual(condition["valid_frame_fraction"]["n"], 6)
            self.assertEqual(condition["usable_transition_count"]["n"], 6)
        self.assertIn("rho in {0, 0.5, 1}", report["waveform_correlation"])

    def test_requires_six_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_correlation_audit(tmp, seeds=5)


if __name__ == "__main__":
    unittest.main()
