import json
import math
import tempfile
import unittest
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .parameter_sweep import build_parameter_sweep
    from .feature_extraction import (
        FEATURE_NAMES, extract_audio_features, extract_feature_dataset,
    )
    from .envelope_counterfactual import apply_envelope_counterfactual
except ImportError:
    from generator import SceneConfig, render_scene
    from parameter_sweep import build_parameter_sweep
    from feature_extraction import (
        FEATURE_NAMES, extract_audio_features, extract_feature_dataset,
    )
    from envelope_counterfactual import apply_envelope_counterfactual


class FeatureExtractionTests(unittest.TestCase):
    def test_audio_features_have_fixed_finite_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "scene.wav"
            render_scene(SceneConfig(duration_s=0.5, source_count=1,
                placement_pan=0.25, movement_extent=0.1, stereo_width=0.4), wav)
            result = extract_audio_features(wav)
            self.assertEqual(set(result["features"]), set(FEATURE_NAMES))
            for value in result["features"].values():
                if value is not None:
                    self.assertTrue(abs(value) < float("inf"))
            self.assertEqual(result["feature_schema_version"], "0.6.0")
            self.assertGreaterEqual(result["features"]["content_zero_crossing_rate"], 0.0)
            self.assertLessEqual(result["features"]["content_zero_crossing_rate"], 1.0)
            self.assertGreaterEqual(result["features"]["content_spectral_flatness"], 0.0)
            self.assertLessEqual(result["features"]["content_spectral_flatness"], 1.0)
            self.assertGreaterEqual(result["features"]["content_spectral_centroid_hz"], 0.0)
            self.assertLessEqual(result["features"]["content_spectral_centroid_hz"], 6000.0)

    def test_equal_power_pan_excursion_separates_static_and_moving_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            static_wav = root / "static.wav"
            moving_wav = root / "moving.wav"
            common = dict(seed=41, sample_rate=12000, duration_s=2.0,
                          source_count=1, placement_pan=0.0,
                          stereo_width=0.0, reverb_decay_s=0.0,
                          source_level_db=-6.0, source_kinds=("harmonic",))
            render_scene(SceneConfig(**common, movement_extent=0.0), static_wav)
            render_scene(SceneConfig(**common, movement_extent=0.2,
                                     movement_cycles=1.0), moving_wav)
            static = extract_audio_features(static_wav)["features"]
            moving = extract_audio_features(moving_wav)["features"]
            self.assertLess(static["pan_position_p90_p10_range"], 0.04)
            self.assertGreater(moving["pan_position_p90_p10_range"],
                               static["pan_position_p90_p10_range"] + 0.08)
            self.assertGreater(moving["pan_position_std"], static["pan_position_std"])
            self.assertGreater(moving["pan_total_variation"], static["pan_total_variation"])
            self.assertGreaterEqual(moving["pan_direction_reversals"], 1.0)
            self.assertLess(static["pan_total_variation"], 0.05)
            self.assertIsNotNone(moving["pan_autocorrelation_peak"])

    def test_feature_extraction_uses_only_valid_energy_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "scene.wav"
            render_scene(SceneConfig(duration_s=1.0, source_count=1,
                movement_extent=0.2, source_kinds=("harmonic",)), wav)
            result = extract_audio_features(wav)
            self.assertTrue(all(abs(value) < float("inf")
                                for value in result["features"].values()))
            self.assertEqual(result["feature_schema_version"], "0.6.0")

    def test_transient_descriptor_stays_bounded_under_strong_percussive_decay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / "percussive.wav"
            decayed = root / "percussive-decayed.wav"
            render_scene(SceneConfig(
                seed=771, sample_rate=12000, duration_s=2.0,
                source_count=1, placement_pan=0.0, movement_extent=0.12,
                movement_cycles=1.0, stereo_width=0.0,
                reverb_decay_s=0.0, source_level_db=-6.0,
                source_kinds=("percussive",),
            ), base)
            apply_envelope_counterfactual(base, decayed, "strong_decay")
            features = extract_audio_features(decayed)["features"]
            self.assertLessEqual(
                features["content_transient_ratio"],
                math.log1p(32768.0) + 1e-12,
            )
            self.assertTrue(all(
                value is None or abs(value) < 1e4
                for value in features.values()
            ))

    def test_dataset_extraction_keeps_targets_separate_and_drops_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records, _ = build_parameter_sweep(
                root, {"train": 2, "validation": 1, "test": 1}, render=True)
            summary = extract_feature_dataset(
                root / "manifest.jsonl", root, root / "features.jsonl")
            rows = [json.loads(line) for line in
                    (root / "features.jsonl").read_text().splitlines()]
            self.assertEqual(summary["record_count"], len(records))
            self.assertTrue(summary["targets_separate_from_features"])
            self.assertFalse(summary["contains_generator_config"])
            self.assertFalse(summary["contains_audio_paths"])
            self.assertEqual(len(rows), 4)
            self.assertNotIn("config", rows[0])
            self.assertNotIn("audio_file", rows[0])
            self.assertIn("strata", rows[0])
            self.assertEqual(set(rows[0]["strata"]), {
                "source_kind", "stereo_width_band", "movement_cycles_band", "source_level_band"
            })
            self.assertNotIn("strata", rows[0]["features"])
            self.assertTrue(set(rows[0]["features"]).isdisjoint(rows[0]["targets"]))

    def test_rejects_audio_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.jsonl"
            manifest.write_text(json.dumps({
                "scene_id": "escape", "split": "train", "audio_file": "../outside.wav",
                "targets": {}, "truth_semantics": "synthetic"
            }) + "\n")
            with self.assertRaises(ValueError):
                extract_feature_dataset(manifest, root, root / "features.jsonl")


    def test_content_descriptors_distinguish_controlled_harmonic_and_noise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            common = dict(seed=73, sample_rate=12000, duration_s=2.0,
                          source_count=1, placement_pan=0.0,
                          movement_extent=0.0, stereo_width=0.0,
                          reverb_decay_s=0.0, source_level_db=-6.0)
            harmonic_wav = root / "harmonic.wav"
            noise_wav = root / "noise.wav"
            render_scene(SceneConfig(**common, source_kinds=("harmonic",)), harmonic_wav)
            render_scene(SceneConfig(**common, source_kinds=("noise",)), noise_wav)
            harmonic = extract_audio_features(harmonic_wav)["features"]
            noise = extract_audio_features(noise_wav)["features"]

            # These are controlled synthetic separability checks, not a source classifier.
            self.assertGreater(noise["content_zero_crossing_rate"],
                               harmonic["content_zero_crossing_rate"])
            self.assertGreater(noise["content_spectral_flatness"],
                               harmonic["content_spectral_flatness"])

    def test_content_descriptors_are_deterministic_for_identical_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "first.wav"
            second = root / "second.wav"
            config = SceneConfig(seed=91, duration_s=1.0, source_count=1,
                                 movement_extent=0.0, source_kinds=("harmonic",))
            render_scene(config, first)
            render_scene(config, second)
            self.assertEqual(
                extract_audio_features(first)["features"],
                extract_audio_features(second)["features"],
            )


    def test_content_descriptors_are_stable_under_source_level_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            quiet_wav = root / "quiet.wav"
            loud_wav = root / "loud.wav"
            common = dict(seed=117, sample_rate=12000, duration_s=1.5,
                          source_count=1, placement_pan=0.0,
                          movement_extent=0.0, stereo_width=0.0,
                          reverb_decay_s=0.0, source_kinds=("noise",))
            render_scene(SceneConfig(**common, source_level_db=-18.0), quiet_wav)
            render_scene(SceneConfig(**common, source_level_db=-3.0), loud_wav)
            quiet = extract_audio_features(quiet_wav)["features"]
            loud = extract_audio_features(loud_wav)["features"]
            for name in (
                "content_zero_crossing_rate", "content_crest_factor_db",
                "content_rms_envelope_cv", "content_transient_ratio",
                "content_spectral_flatness",
            ):
                self.assertAlmostEqual(quiet[name], loud[name], delta=0.01, msg=name)
            # Centroid is reported in Hz; allow a small PCM16 quantization delta.
            self.assertAlmostEqual(
                quiet["content_spectral_centroid_hz"],
                loud["content_spectral_centroid_hz"], delta=0.05,
                msg="content_spectral_centroid_hz",
            )


if __name__ == "__main__":
    unittest.main()
