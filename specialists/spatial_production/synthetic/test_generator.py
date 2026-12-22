import json
import math
import random
import tempfile
import unittest
import wave
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene, _source
except ImportError:
    from generator import SceneConfig, render_scene, _source


class SyntheticGeneratorTests(unittest.TestCase):
    def test_seed_reproduces_identical_pcm(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.wav", Path(tmp) / "b.wav"
            render_scene(SceneConfig(seed=42), a)
            render_scene(SceneConfig(seed=42), b)
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_manifest_records_construction_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "scene.wav"
            manifest = render_scene(SceneConfig(seed=9, stereo_width=0.6,
                placement_pan=-0.4, movement_extent=0.2, reverb_decay_s=0.8), wav_path)
            saved = json.loads(wav_path.with_suffix(".wav.json").read_text())
            self.assertEqual(saved, manifest)
            self.assertEqual(saved["construction_truth"]["stereo_width"], 0.6)
            self.assertEqual(saved["construction_truth"]["placement_pan"], -0.4)
            self.assertEqual(saved["construction_truth"]["movement_extent"], 0.2)
            self.assertEqual(saved["construction_truth"]["reverb_decay_s"], 0.8)

    def test_wave_is_stereo_pcm16_with_expected_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scene.wav"
            render_scene(SceneConfig(sample_rate=12000, duration_s=0.5), path)
            with wave.open(str(path), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 2)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 12000)
                self.assertEqual(wf.getnframes(), 6000)

    def test_independent_source_motion_and_recipe_families_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "independent.wav"
            config = SceneConfig(duration_s=0.5, source_count=3,
                source_pan_offsets=(-0.7, 0.0, 0.7),
                source_movement_extents=(0.0, 0.4, 0.8),
                source_kinds=("harmonic", "percussive", "noise"),
                source_level_offsets_db=(0.0, -12.0, 6.0))
            manifest = render_scene(config, path)
            self.assertEqual(manifest["construction_truth"]["source_pan_offsets"],
                             [-0.7, 0.0, 0.7])
            self.assertEqual(manifest["construction_truth"]["source_kinds"],
                             ["harmonic", "percussive", "noise"])
            self.assertEqual(manifest["construction_truth"]["source_level_offsets_db"],
                             [0.0, -12.0, 6.0])
            self.assertGreater(path.stat().st_size, 44)

    def test_explicit_frequency_offsets_allow_identical_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "overlap.wav"
            manifest = render_scene(SceneConfig(duration_s=0.25, source_count=2,
                source_frequency_offsets_hz=(0.0, 0.0)), path)
            self.assertEqual(manifest["construction_truth"]["source_frequency_offsets_hz"],
                             [0.0, 0.0])

    def test_source_envelope_modulation_is_deterministic_and_manifested(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = SceneConfig(
                seed=23, source_count=2, duration_s=0.5,
                source_pan_offsets=(-0.5, 0.5),
                source_envelope_modulation_depths=(0.8, 0.8),
                source_envelope_modulation_rates_hz=(1.2, 1.2),
                source_envelope_modulation_phases_rad=(0.0, 3.141592653589793),
            )
            a, b = root / "a.wav", root / "b.wav"
            manifest = render_scene(config, a)
            render_scene(config, b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            truth = manifest["construction_truth"]
            self.assertEqual(truth["source_envelope_modulation_depths"], [0.8, 0.8])
            self.assertEqual(truth["source_envelope_modulation_rates_hz"], [1.2, 1.2])
            self.assertEqual(truth["source_envelope_modulation_phases_rad"],
                             [0.0, 3.141592653589793])

    def test_invalid_controls_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                render_scene(SceneConfig(stereo_width=1.5), Path(tmp) / "bad.wav")
            with self.assertRaises(ValueError):
                render_scene(SceneConfig(source_count=2, source_pan_offsets=(0.1,)),
                             Path(tmp) / "bad_pan.wav")
            with self.assertRaises(ValueError):
                render_scene(SceneConfig(source_count=2,
                    source_level_offsets_db=(0.0,)), Path(tmp) / "bad_level_count.wav")
            with self.assertRaises(ValueError):
                render_scene(SceneConfig(source_count=2,
                    source_level_offsets_db=(0.0, 25.0)), Path(tmp) / "bad_level_range.wav")
            with self.assertRaises(ValueError):
                render_scene(SceneConfig(source_count=2,
                    source_frequency_offsets_hz=(0.0,)), Path(tmp) / "bad_freq.wav")
            with self.assertRaises(ValueError):
                render_scene(SceneConfig(source_count=2,
                    source_frequency_offsets_hz=(-500.0, 0.0)), Path(tmp) / "negative_freq.wav")
            with self.assertRaises(ValueError):
                render_scene(SceneConfig(seed=906, source_seed=764,
                    sample_rate=8000, source_count=1,
                    source_frequency_offsets_hz=(3820.0,)),
                    Path(tmp) / "source_seed_nyquist.wav")


    def test_source_waveform_correlation_is_controlled_and_manifested(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = SceneConfig(seed=81, source_count=2, duration_s=0.5,
                source_kinds=("noise", "noise"),
                source_waveform_group_ids=(4, 4),
                source_waveform_correlation=(0.65, 0.65))
            path = Path(tmp) / "correlated.wav"
            manifest = render_scene(config, path)
            truth = manifest["construction_truth"]
            self.assertEqual(truth["source_waveform_group_ids"], [4, 4])
            self.assertEqual(truth["source_waveform_correlation"], [0.65, 0.65])
            self.assertGreater(path.stat().st_size, 44)

    def test_partial_waveform_correlation_matches_requested_noise_mixture(self):
        count = 7000
        rho = 0.6
        shared_a, shared_b = random.Random(99001), random.Random(99001)
        independent_a, independent_b = random.Random(11), random.Random(22)
        a, b = [], []
        for i in range(count):
            a.append(_source(i, 8000, 1.0, 180.0, 0.3, independent_a, "noise",
                             shared_a, rho))
            b.append(_source(i, 8000, 1.0, 180.0, 0.3, independent_b, "noise",
                             shared_b, rho))
        mean_a, mean_b = sum(a) / count, sum(b) / count
        covariance = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b))
        variance_a = sum((x - mean_a) ** 2 for x in a)
        variance_b = sum((y - mean_b) ** 2 for y in b)
        measured = covariance / math.sqrt(variance_a * variance_b)
        self.assertAlmostEqual(measured, rho, delta=0.06)

    def test_waveform_correlation_controls_require_valid_groups_and_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = (
                SceneConfig(source_count=2, source_waveform_correlation=(0.5, 0.5)),
                SceneConfig(source_count=2, source_waveform_group_ids=(0,)),
                SceneConfig(source_count=2, source_waveform_group_ids=(-1, 0)),
                SceneConfig(source_count=2, source_waveform_group_ids=(0, 0),
                            source_waveform_correlation=(0.5, 1.1)),
            )
            for index, config in enumerate(cases):
                with self.subTest(index=index), self.assertRaises(ValueError):
                    render_scene(config, Path(tmp) / f"bad_correlation_{index}.wav")

    def test_envelope_modulation_requires_complete_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = (
                SceneConfig(source_count=1, source_envelope_modulation_depths=(0.5,)),
                SceneConfig(source_count=1, source_envelope_modulation_rates_hz=(1.0,)),
                SceneConfig(source_count=1, source_envelope_modulation_phases_rad=(0.0,)),
            )
            for index, config in enumerate(cases):
                with self.subTest(index=index), self.assertRaises(ValueError):
                    render_scene(config, Path(tmp) / f"incomplete_{index}.wav")

    def test_envelope_modulation_bounds_are_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            cases = (
                SceneConfig(source_count=1, source_envelope_modulation_depths=(0.96,),
                    source_envelope_modulation_rates_hz=(1.0,),
                    source_envelope_modulation_phases_rad=(0.0,)),
                SceneConfig(source_count=1, source_envelope_modulation_depths=(0.5,),
                    source_envelope_modulation_rates_hz=(20.1,),
                    source_envelope_modulation_phases_rad=(0.0,)),
                SceneConfig(source_count=1, source_envelope_modulation_depths=(0.5,),
                    source_envelope_modulation_rates_hz=(1.0,),
                    source_envelope_modulation_phases_rad=(7.0,)),
            )
            for index, config in enumerate(cases):
                with self.subTest(index=index), self.assertRaises(ValueError):
                    render_scene(config, Path(tmp) / f"out_of_range_{index}.wav")


if __name__ == "__main__":
    unittest.main()
