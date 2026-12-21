import json
import struct
import tempfile
import unittest
import wave
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .source_references import render_source_references
except ImportError:
    from generator import SceneConfig, render_scene
    from source_references import render_source_references


class SourceReferenceTests(unittest.TestCase):
    def test_exports_one_stereo_reference_per_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = SceneConfig(duration_s=0.25, source_count=3,
                source_pan_offsets=(-0.6, 0.0, 0.6),
                source_movement_extents=(0.0, 0.3, 0.0),
                source_kinds=("harmonic", "percussive", "noise"),
                source_level_offsets_db=(0.0, -9.0, 3.0))
            manifest = render_source_references(config, tmp)
            self.assertEqual(len(manifest["sources"]), 3)
            self.assertEqual(manifest["sources"][2]["recipe"], "noise")
            self.assertEqual(manifest["sources"][1]["source_level_offset_db"], -9.0)
            for row in manifest["sources"]:
                with wave.open(str(Path(tmp) / row["file"]), "rb") as wf:
                    self.assertEqual(wf.getnchannels(), 2)
                    self.assertEqual(wf.getsampwidth(), 2)
                    self.assertEqual(wf.getframerate(), config.sample_rate)
            saved = json.loads((Path(tmp) / "references.json").read_text())
            self.assertEqual(saved, manifest)
            self.assertIn("pre-width", saved["reference_semantics"])

    def test_reference_count_tracks_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = render_source_references(
                SceneConfig(duration_s=0.1, source_count=1), tmp)
            self.assertEqual(len(manifest["sources"]), 1)

    def test_relative_level_offsets_change_reference_energy(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = SceneConfig(seed=77, source_seed=90210, duration_s=0.5,
                sample_rate=12000, source_count=2,
                source_kinds=("harmonic", "harmonic"),
                source_pan_offsets=(0.0, 0.0),
                source_frequency_offsets_hz=(0.0, 0.0),
                source_level_offsets_db=(0.0, -20.0))
            manifest = render_source_references(config, tmp)
            rms_values = []
            for row in manifest["sources"]:
                with wave.open(str(Path(tmp) / row["file"]), "rb") as wf:
                    samples = struct.unpack("<" + "h" * (wf.getnframes() * 2),
                                             wf.readframes(wf.getnframes()))
                rms_values.append((sum(value * value for value in samples) /
                                   len(samples)) ** 0.5)
            self.assertAlmostEqual(rms_values[1] / rms_values[0], 0.1, delta=0.015)

    def test_reference_sum_reconstructs_dry_spatial_mix(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = SceneConfig(seed=22, duration_s=0.3, source_count=3,
                source_pan_offsets=(-0.6, 0.0, 0.6),
                source_movement_extents=(0.0, 0.25, 0.0),
                source_kinds=("harmonic", "percussive", "noise"),
                source_level_offsets_db=(0.0, -18.0, 6.0), source_seed=90210)
            mix = Path(tmp) / "mix.wav"
            refs = Path(tmp) / "refs"
            render_scene(config, mix)
            render_source_references(config, refs)
            with wave.open(str(mix), "rb") as wf:
                mix_samples = struct.unpack("<" + "h" * (wf.getnframes() * 2),
                                            wf.readframes(wf.getnframes()))
            summed = [0] * len(mix_samples)
            for row in json.loads((refs / "references.json").read_text())["sources"]:
                with wave.open(str(refs / row["file"]), "rb") as wf:
                    samples = struct.unpack("<" + "h" * (wf.getnframes() * 2),
                                             wf.readframes(wf.getnframes()))
                summed = [a + b for a, b in zip(summed, samples)]
            self.assertLessEqual(max(abs(a-b) for a, b in zip(mix_samples, summed)), 4)


if __name__ == "__main__":
    unittest.main()
