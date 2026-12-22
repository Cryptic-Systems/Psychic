import unittest

from specialists.shared.counterfactual import run_matched_counterfactual
from specialists.spatial_production.synthetic.generator import SceneConfig


class SharedSceneCounterfactualTests(unittest.TestCase):
    def _config(self, width):
        return SceneConfig(
            seed=512,
            sample_rate=24000,
            duration_s=10.0,
            source_count=2,
            source_kinds=("harmonic", "percussive"),
            source_pan_offsets=(-0.25, 0.25),
            movement_extent=0.18,
            movement_cycles=1.0,
            stereo_width=width,
        )

    def test_single_parameter_pair_reports_independent_feature_deltas(self):
        result = run_matched_counterfactual(
            self._config(0.0), self._config(0.25), "stereo_width"
        )
        self.assertEqual(result["changed_parameter"], "stereo_width")
        self.assertNotEqual(
            result["reference_audio_sha256"], result["variant_audio_sha256"]
        )
        self.assertEqual(result["participating_specialists"], [
            "rhythm_percussion", "spatial_production"
        ])
        self.assertFalse(result["fusion_performed"])
        self.assertIn("no perceptual correctness", result["interpretation"])
        self.assertEqual(
            set(result["specialists"]),
            {"rhythm_percussion", "spatial_production"},
        )
        for specialist in result["specialists"].values():
            self.assertGreater(specialist["feature_count"], 0)
            self.assertEqual(
                specialist["feature_count"],
                len(specialist["features"]),
            )
            for feature in specialist["features"]:
                self.assertIn("reference_status", feature)
                self.assertIn("variant_status", feature)
                if feature["delta"] is not None:
                    self.assertIsInstance(feature["delta"], (int, float))

    def test_rejects_more_than_one_changed_configuration_field(self):
        reference = self._config(0.0)
        variant = SceneConfig(
            seed=512,
            sample_rate=24000,
            duration_s=10.0,
            source_count=2,
            source_kinds=("harmonic", "percussive"),
            source_pan_offsets=(-0.25, 0.25),
            movement_extent=0.30,
            movement_cycles=1.0,
            stereo_width=0.25,
        )
        with self.assertRaisesRegex(ValueError, "exactly the declared"):
            run_matched_counterfactual(reference, variant, "stereo_width")


if __name__ == "__main__":
    unittest.main()
