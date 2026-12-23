import tempfile
import unittest
from unittest.mock import patch

from . import movement_geometry_width_factorial_audit as audit


class MovementGeometryWidthFactorialAuditTests(unittest.TestCase):
    def test_factorial_is_matched_audio_only_and_aggregate_only(self):
        calls = []

        def fake_extract(path):
            calls.append((path, (), {}))
            return {"features": {name: 0.25 for name in audit.FEATURE_NAMES}}

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(audit, "render_scene") as render:
                with patch.object(audit, "extract_audio_features", side_effect=fake_extract):
                    report = audit.run_factorial_audit(tmp, seed_count=6)

        self.assertEqual(report["rendered_scene_count"], 6 * 13)
        self.assertEqual(len(calls), 6 * 13)
        self.assertEqual(render.call_count, 6 * 13)
        self.assertEqual(len(report["movement_effects_at_fixed_geometry"]), 3)
        self.assertEqual(len(report["geometry_effects_at_fixed_movement"]), 3)
        self.assertEqual(len(report["width_effects_at_fixed_movement"]), 2)
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_features_retained"])
        self.assertFalse(report["renderer_settings_passed_to_extractor"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        self.assertFalse(report["production_features_changed"])
        sample = report["movement_effects_at_fixed_geometry"]["sep_0.6"]["one_moves_0.2"]
        self.assertEqual(sample["pan_total_variation"]["valid_pair_count"], 6)
        self.assertEqual(sample["pan_total_variation"]["excluded_pair_count"], 0)

    def test_rejects_too_few_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                audit.run_factorial_audit(tmp, seed_count=5)


if __name__ == "__main__":
    unittest.main()
