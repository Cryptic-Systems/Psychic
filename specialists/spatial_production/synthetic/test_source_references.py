import json
import tempfile
import unittest
import wave
from pathlib import Path

try:
    from .generator import SceneConfig
    from .source_references import render_source_references
except ImportError:
    from generator import SceneConfig
    from source_references import render_source_references


class SourceReferenceTests(unittest.TestCase):
    def test_exports_one_stereo_reference_per_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = SceneConfig(duration_s=0.25, source_count=3,
                source_pan_offsets=(-0.6, 0.0, 0.6),
                source_movement_extents=(0.0, 0.3, 0.0),
                source_kinds=("harmonic", "percussive", "noise"))
            manifest = render_source_references(config, tmp)
            self.assertEqual(len(manifest["sources"]), 3)
            self.assertEqual(manifest["sources"][2]["recipe"], "noise")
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


if __name__ == "__main__":
    unittest.main()
