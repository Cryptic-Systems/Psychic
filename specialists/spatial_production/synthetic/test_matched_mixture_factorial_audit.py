import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import matched_mixture_factorial_audit as audit


class MatchedMixtureFactorialAuditTests(unittest.TestCase):
    def test_design_is_fully_crossed_and_uses_audio_only_features(self):
        calls = []

        def fake_extract(path):
            calls.append(path)
            return {"features": {name: 0.25 for name in audit.FEATURE_NAMES}}

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(audit, "render_scene") as render:
                with patch.object(audit, "extract_audio_features", side_effect=fake_extract):
                    report = audit.run_matched_mixture_audit(tmp, seed_count=6)

        expected = 6 * 3 * 2 * 3 * 3 * 2
        self.assertEqual(report["rendered_scene_count"], expected)
        self.assertEqual(render.call_count, expected)
        self.assertEqual(len(calls), expected)
        self.assertEqual(len(report["movement_effects_at_fixed_nuisance"]), 3)
        self.assertEqual(len(report["geometry_effects_at_fixed_motion"]), 3)
        self.assertEqual(len(report["width_effects_at_fixed_motion"]), 3)
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_features_retained"])
        self.assertFalse(report["renderer_settings_passed_to_extractor"])
        self.assertFalse(report["model_fitted"])
        self.assertFalse(report["threshold_selected"])
        self.assertFalse(report["production_features_changed"])
        effect = report["movement_effects_at_fixed_nuisance"]["harmonic_noise_2"]["balanced"]["g0.6_w0.0_one_moves"]
        self.assertEqual(effect["pan_total_variation"]["valid_pair_count"], 6)

    def test_source_profiles_and_motion_controls_are_consistent(self):
        self.assertEqual(audit._motion_extents(3, "one_moves"), (0.2, 0.0, 0.0))
        self.assertEqual(audit._motion_extents(3, "all_move"), (0.2, 0.2, 0.2))
        self.assertEqual(audit._level_offsets(3, "moving_source_quiet", "one_moves"), (-12.0, 0.0, 0.0))
        self.assertEqual(audit._source_pans(3, 0.6), (-0.6, 0.0, 0.6))

    def test_creates_missing_temporary_output_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "new-output-root"
            with patch.object(audit, "render_scene"):
                with patch.object(audit, "extract_audio_features", return_value={"features": {name: 0.25 for name in audit.FEATURE_NAMES}}):
                    audit.run_matched_mixture_audit(output, seed_count=6)
            self.assertTrue(output.is_dir())

    def test_rejects_too_few_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                audit.run_matched_mixture_audit(tmp, seed_count=5)


if __name__ == "__main__":
    unittest.main()
