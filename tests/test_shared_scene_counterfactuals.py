import dataclasses
import os
import unittest
from pathlib import Path

from specialists.shared.counterfactual import run_matched_counterfactual
from specialists.spatial_production.synthetic.generator import SceneConfig


class SharedSceneCounterfactualTests(unittest.TestCase):
    def _config(self):
        return SceneConfig(
            seed=512,
            sample_rate=24000,
            duration_s=10.0,
            source_count=2,
            source_kinds=("harmonic", "percussive"),
            source_pan_offsets=(-0.25, 0.25),
            movement_extent=0.18,
            movement_cycles=1.0,
            stereo_width=0.15,
        )

    def _run_pair(self, reference, variant, changed_parameter):
        result = run_matched_counterfactual(
            reference,
            variant,
            changed_parameter,
            bass_bridge_path=os.environ.get("PSYCHIC_BASS_WAV_BRIDGE"),
            tonal_bridge_path=os.environ.get("PSYCHIC_TONAL_WAV_BRIDGE"),
        )
        self.assertEqual(result["changed_parameter"], changed_parameter)
        self.assertNotEqual(
            result["reference_audio_sha256"], result["variant_audio_sha256"]
        )
        self.assertFalse(result["fusion_performed"])
        self.assertIn("no perceptual correctness", result["interpretation"])
        expected = {
            "rhythm_percussion",
            "spatial_production",
            "bass_character",
            "tonal_harmonic",
        }
        self.assertEqual(set(result["participating_specialists"]), expected)
        self.assertEqual(set(result["specialists"]), expected)
        for specialist in result["specialists"].values():
            self.assertGreater(specialist["feature_count"], 0)
            self.assertEqual(
                specialist["feature_count"], len(specialist["features"])
            )
            for feature in specialist["features"]:
                self.assertIn("reference_status", feature)
                self.assertIn("variant_status", feature)
                if feature["delta"] is not None:
                    self.assertIsInstance(feature["delta"], (int, float))
        return result

    @unittest.skipUnless(
        all(
            os.environ.get(name) and Path(os.environ[name]).is_file()
            for name in (
                "PSYCHIC_BASS_WAV_BRIDGE",
                "PSYCHIC_TONAL_WAV_BRIDGE",
            )
        ),
        "native Bass/Tonal bridges are supplied by the dedicated CTest integration",
    )
    def test_one_factor_counterfactual_matrix_runs_all_four_specialists(self):
        base = self._config()
        cases = (
            ("stereo_width", dataclasses.replace(base, stereo_width=0.35)),
            ("movement_extent", dataclasses.replace(base, movement_extent=0.32)),
            ("source_spacing_hz", dataclasses.replace(base, source_spacing_hz=260.0)),
            ("reverb_decay_s", dataclasses.replace(base, reverb_decay_s=0.45)),
            (
                "source_level_offsets_db",
                dataclasses.replace(base, source_level_offsets_db=(0.0, -12.0)),
            ),
        )
        for parameter, variant in cases:
            with self.subTest(changed_parameter=parameter):
                self._run_pair(base, variant, parameter)

    def test_rejects_more_than_one_changed_configuration_field(self):
        reference = self._config()
        variant = dataclasses.replace(
            reference, movement_extent=0.30, stereo_width=0.25
        )
        with self.assertRaisesRegex(ValueError, "exactly the declared"):
            run_matched_counterfactual(reference, variant, "stereo_width")


if __name__ == "__main__":
    unittest.main()
