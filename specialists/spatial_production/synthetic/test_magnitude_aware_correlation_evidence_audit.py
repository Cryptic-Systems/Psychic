import tempfile
import unittest
from unittest.mock import patch

from . import magnitude_aware_correlation_evidence_audit as audit


class MagnitudeAwareEvidenceAuditTests(unittest.TestCase):
    def test_small_counterfactual_grid_reports_support_and_magnitude(self):
        with patch.object(audit, "CORRELATIONS", (0.0, 1.0)), \
             patch.object(audit, "LEVEL_DIFFERENCES_DB", (0.0,)), \
             patch.object(audit, "MOVEMENT_EXTENTS", (0.0, 0.15)), \
             patch.object(audit, "ENVELOPE_RECIPES", ("flat",)):
            with tempfile.TemporaryDirectory() as tmp:
                report = audit.run_evidence_floor_audit(tmp, seeds=6, seed_offset=73000)
        self.assertEqual(report["condition_count"], 4)
        self.assertEqual(report["scene_count"], 24)
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_metrics_retained"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        self.assertFalse(report["production_features_changed"])
        for condition in report["conditions"]:
            self.assertEqual(condition["scene_count"], 6)
            self.assertEqual(set(condition["magnitude_floor_support"]), {"0.01", "0.03", "0.1"})
            for result in condition["magnitude_floor_support"].values():
                self.assertGreaterEqual(result["support_fraction"], 0.0)
                self.assertLessEqual(result["support_fraction"], 1.0)

    def test_requires_six_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                audit.run_evidence_floor_audit(tmp, seeds=5)


if __name__ == "__main__":
    unittest.main()
