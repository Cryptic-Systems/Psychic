import tempfile
import unittest
from pathlib import Path

try:
    from .feature_extraction import extract_feature_dataset
    from .parameter_sweep import build_parameter_sweep
    from .quality_error_audit import audit_quality_error
except ImportError:
    from feature_extraction import extract_feature_dataset
    from parameter_sweep import build_parameter_sweep
    from quality_error_audit import audit_quality_error


class QualityErrorAuditTests(unittest.TestCase):
    def test_audit_uses_untouched_test_and_keeps_quality_out_of_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_parameter_sweep(
                root, {"train": 8, "validation": 4, "test": 8}, render=True
            )
            features = root / "features.jsonl"
            extract_feature_dataset(root / "manifest.jsonl", root, features)
            report = audit_quality_error(features, root / "manifest.jsonl", root)
            self.assertEqual(report["test_scene_count"], 8)
            self.assertEqual(report["split_policy"], "fit on train only; audit untouched test scenes only")
            self.assertFalse(report["quality_metrics_are_model_inputs"])
            self.assertFalse(report["quality_thresholds_calibrated"])
            self.assertEqual(sum(
                group["scene_count"] for group in report["coverage_quartiles"].values()
            ), 8)
            self.assertIn("pearson_r", report["absolute_error_vs_valid_window_fraction"])
            self.assertIn("within_source_error_associations",
                          report["source_kind_report_only"]["harmonic"])
            self.assertIn("absolute_error_vs_valid_window_fraction",
                          report["source_kind_report_only"]["harmonic"]["within_source_error_associations"])
            self.assertNotIn("per_scene_records", report)


if __name__ == "__main__":
    unittest.main()
