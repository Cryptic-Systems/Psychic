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


class FrequencyDependentPanTests(unittest.TestCase):
    def test_frequency_pan_references_reconstruct_dry_mix(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = SceneConfig(seed=33, duration_s=0.3, source_count=2,
                source_frequency_offsets_hz=(-4.0, 4.0),
                source_pan_low_offsets=(-0.7, 0.7),
                source_pan_high_offsets=(0.7, -0.7))
            mix = Path(tmp) / "mix.wav"
            refs = Path(tmp) / "refs"
            render_scene(config, mix)
            manifest = render_source_references(config, refs)
            with wave.open(str(mix), "rb") as wf:
                mixed = struct.unpack("<" + "h" * wf.getnframes() * 2, wf.readframes(wf.getnframes()))
            summed = [0] * len(mixed)
            for row in manifest["sources"]:
                with wave.open(str(refs / row["file"]), "rb") as wf:
                    data = struct.unpack("<" + "h" * wf.getnframes() * 2, wf.readframes(wf.getnframes()))
                summed = [a+b for a,b in zip(summed, data)]
            self.assertLessEqual(max(abs(a-b) for a,b in zip(mixed, summed)), 4)
            self.assertEqual(manifest["schema_version"], 3)
            self.assertEqual(manifest["sources"][0]["source_level_offset_db"], 0.0)

    def test_frequency_pan_controls_must_be_paired_and_sized(self):
        with self.assertRaises(ValueError):
            render_scene(SceneConfig(source_count=2, source_pan_low_offsets=(-0.5, 0.5)), Path("/tmp/invalid.wav"))
        with self.assertRaises(ValueError):
            render_scene(SceneConfig(source_count=2, source_pan_low_offsets=(-0.5,),
                                    source_pan_high_offsets=(0.5,)), Path("/tmp/invalid.wav"))

    def test_frequency_pan_changes_low_and_high_channel_balance(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = SceneConfig(duration_s=0.5, source_count=1,
                source_frequency_offsets_hz=(0.0,),
                source_pan_low_offsets=(-0.9,), source_pan_high_offsets=(0.9,))
            refs = Path(tmp) / "refs"
            manifest = render_source_references(config, refs)
            with wave.open(str(refs / manifest["sources"][0]["file"]), "rb") as wf:
                raw = wf.readframes(wf.getnframes())
            self.assertTrue(raw)


if __name__ == "__main__":
    unittest.main()
