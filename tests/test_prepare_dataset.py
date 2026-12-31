import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.model_training.prepare_dataset import prepare, split_for_group


class DatasetPreparationTests(unittest.TestCase):
    def test_group_split_is_deterministic(self):
        self.assertEqual(split_for_group("opaque-track"), split_for_group("opaque-track"))
        self.assertIn(split_for_group("opaque-track"), {"train", "validation", "test"})

    def test_prepares_native_features_with_human_labels_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audio = root / "audio"
            audio.mkdir()
            source = audio / "track.mp3"
            source.write_bytes(b"approved-audio-bytes")
            lock = root / "manifest.lock.jsonl"
            lock.write_text(json.dumps({
                "id": "record-1", "track_group_id": "track-group-1", "split_group_id": "artist-album-group-1",
                "audio_file": "audio/track.mp3",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "license": "CC-BY-4.0", "source": "fixture dataset",
                "attribution": "Fixture Creator", "bass_character": "deep_sub_dominant",
                "labeler": "reviewer-1", "label_confidence": 0.9,
            }) + "\n", encoding="utf-8")
            output = root / "prepared.jsonl"
            def fake_decode(src, dst, ffmpeg):
                dst.write_bytes(b"wav")
            class Result:
                stdout = json.dumps({"feature_schema_version": 1, "features": [0.5] * 19, "heuristic": {"label": "deep_sub_dominant", "confidence": 0.8}})
                stderr = ""
            with patch("tools.model_training.prepare_dataset.decode_to_wav", side_effect=fake_decode), \
                 patch("subprocess.run", return_value=Result()):
                summary = prepare(lock, root, Path("extractor"), output)
            row = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(summary["records"], 1)
            self.assertEqual(row["split_group_id"], "artist-album-group-1")
            self.assertEqual(len(row["features"]), 19)
            self.assertEqual(row["heuristic"]["label"], "deep_sub_dominant")
            self.assertEqual(row["heuristic"]["label"], "deep_sub_dominant")
            self.assertEqual(row["labels"]["bass_character"], "deep_sub_dominant")
            self.assertEqual(row["provenance"]["audio_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())

    def test_explicitly_prepares_schema_v2(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "track.mp3"
            source.write_bytes(b"approved-audio-bytes")
            lock = root / "manifest.lock.jsonl"
            lock.write_text(json.dumps({
                "id": "record-v2", "track_group_id": "track-v2",
                "audio_file": "track.mp3",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "license": "CC0-1.0", "source": "fixture",
                "attribution": "Fixture Creator", "bass_character": "broad_or_balanced",
                "labeler": "reviewer", "label_confidence": 0.95,
            }) + "\n", encoding="utf-8")
            class Result:
                stdout = json.dumps({"feature_schema_version": 2, "features": [0.4] * 23})
                stderr = ""
            with patch("tools.model_training.prepare_dataset.decode_to_wav",
                       side_effect=lambda src, dst, ffmpeg: dst.write_bytes(b"wav")), \
                 patch("subprocess.run", return_value=Result()):
                summary = prepare(lock, root, Path("extractor"), root / "v2.jsonl",
                                  schema_version=2)
            row = json.loads((root / "v2.jsonl").read_text(encoding="utf-8"))
            self.assertEqual(summary["feature_schema_version"], 2)
            self.assertEqual(summary["feature_count"], 23)
            self.assertEqual(row["feature_schema_version"], 2)
            self.assertEqual(len(row["features"]), 23)

    def test_refuses_unlabelled_or_duplicate_track_entries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            audio = root / "track.wav"
            audio.write_bytes(b"audio")
            base = {
                "id": "record-1", "track_group_id": "same-track",
                "audio_file": "track.wav",
                "sha256": hashlib.sha256(audio.read_bytes()).hexdigest(),
                "license": "CC0-1.0", "source": "dataset", "attribution": "creator",
            }
            lock = root / "lock.jsonl"
            lock.write_text(json.dumps(base) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "human bass_character label"):
                prepare(lock, root, Path("extractor"), root / "out.jsonl")

    def test_rejects_path_traversal_and_license_not_allowed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root.parent / "outside-audio"
            outside.write_bytes(b"audio")
            try:
                item = {
                    "id": "record-1", "track_group_id": "track-1",
                    "audio_file": "../outside-audio",
                    "sha256": hashlib.sha256(b"audio").hexdigest(),
                    "license": "CC-BY-NC-4.0", "source": "dataset",
                    "attribution": "creator", "bass_character": "deep_sub_dominant",
                    "labeler": "reviewer", "label_confidence": 0.9,
                }
                lock = root / "lock.jsonl"
                lock.write_text(json.dumps(item) + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "license not allowlisted"):
                    prepare(lock, root, Path("extractor"), root / "out.jsonl")
            finally:
                outside.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
