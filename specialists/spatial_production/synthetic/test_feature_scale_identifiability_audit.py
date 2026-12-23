import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import feature_scale_identifiability_audit as audit


class FeatureScaleIdentifiabilityAuditTests(unittest.TestCase):
    def test_small_matched_audit_reports_three_families_and_removes_audio(self):
        families = {
            "movement": {
                "baseline": {"source_count": 1, "source_kinds": ("harmonic",),
                             "source_pan_offsets": (0.0,),
                             "source_movement_extents": (0.0,), "stereo_width": 0.0},
                "treatments": {"move": {"source_movement_extents": (0.2,)}},
            },
            "source_geometry": {
                "baseline": {"source_count": 2, "source_kinds": ("harmonic", "noise"),
                             "source_pan_offsets": (-0.1, 0.1),
                             "source_movement_extents": (0.0, 0.0), "stereo_width": 0.0},
                "treatments": {"separate": {"source_pan_offsets": (-0.4, 0.4)}},
            },
            "stereo_width": {
                "baseline": {"source_count": 2, "source_kinds": ("harmonic", "noise"),
                             "source_pan_offsets": (-0.25, 0.25),
                             "source_movement_extents": (0.0, 0.0), "stereo_width": 0.0},
                "treatments": {"wide": {"stereo_width": 0.5}},
            },
        }
        with tempfile.TemporaryDirectory() as tmp, patch.object(audit, "FAMILIES", families):
            report = audit.run_feature_scale_identifiability_audit(tmp, seed_count=6)
            self.assertEqual(report["rendered_scene_count"], 36)
            self.assertEqual(set(report["families"]), set(families))
            self.assertFalse(report["audio_retained"])
            self.assertFalse(report["per_scene_features_retained"])
            self.assertFalse(report["renderer_settings_passed_to_extractor"])
            self.assertFalse(report["model_fitted"])
            self.assertFalse(report["threshold_selected"])
            self.assertFalse(report["production_features_changed"])
            self.assertEqual(list(Path(tmp).iterdir()), [])
            for family in report["families"].values():
                self.assertEqual(family["seed_count"], 6)
                for features in family["paired_treatments"].values():
                    self.assertEqual(set(features), set(audit.FEATURE_NAMES))
                    for summary in features.values():
                        self.assertGreaterEqual(summary["valid_pair_count"], 0)
                        self.assertEqual(
                            summary["valid_pair_count"] + summary["excluded_pair_count"], 6
                        )

    def test_requires_six_independent_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                audit.run_feature_scale_identifiability_audit(tmp, seed_count=5)


if __name__ == "__main__":
    unittest.main()
