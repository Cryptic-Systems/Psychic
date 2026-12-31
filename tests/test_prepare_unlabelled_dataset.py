import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.model_training.prepare_unlabelled_dataset import (
    CorruptAudioError, decode_to_wav, prepare, split_for_group,
)


class UnlabelledDatasetPreparationTests(unittest.TestCase):
    def test_split_is_deterministic(self):
        self.assertEqual(split_for_group("artist:fixture"), split_for_group("artist:fixture"))

    def test_legacy_track_group_is_recomputed_from_artist_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = []
            for record_id, track_id in (("artist-track-a", "track-a"), ("artist-track-b", "track-b")):
                source = root / f"{record_id}.wav"
                source.write_bytes(record_id.encode())
                rows.append({
                    "id": record_id, "track_group_id": track_id,
                    # This was the legacy acquisition default, not an explicit grouping.
                    "split_group_id": track_id, "split_group_method": "explicit",
                    "audio_file": source.name,
                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                    "license": "CC0-1.0", "source": "fixture",
                    "attribution": "fixture artist", "artist": "Fixture Artist",
                })
            lock = root / "legacy.lock.jsonl"
            lock.write_text("".join(json.dumps(row) + "\n" for row in rows))
            class Result:
                returncode = 0
                stdout = json.dumps({"features": [0.5] * 19})
                stderr = ""
            def fake_decode(src, dst, ffmpeg):
                dst.write_bytes(b"decoded wav")
            with patch("tools.model_training.prepare_unlabelled_dataset.decode_to_wav", side_effect=fake_decode), \
                 patch("tools.model_training.prepare_unlabelled_dataset.subprocess.run", return_value=Result()):
                summary = prepare(lock, root, Path("extractor"), root / "features.jsonl")
            features = [json.loads(line) for line in (root / "features.jsonl").read_text().splitlines()]
            self.assertEqual({row["split_group_id"] for row in features}, {"artist:fixture artist"})
            self.assertEqual({row["split_group_method"] for row in features}, {"artist"})
            self.assertEqual({row["split"] for row in features}, {features[0]["split"]})
            self.assertEqual(summary["split_grouping_methods"], {"artist": 2})

    def test_extracts_features_without_inventing_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audio = root / "audio"
            audio.mkdir()
            source = audio / "fixture.mp3"
            source.write_bytes(b"fixture audio bytes")
            lock = root / "manifest.lock.jsonl"
            lock.write_text(json.dumps({
                "id": "record-1", "track_group_id": "track-1",
                "split_group_id": "artist:fixture", "audio_file": "audio/fixture.mp3",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "license": "CC0-1.0", "source": "fixture source",
                "attribution": "Fixture Artist — Fixture Track",
            }) + "\n")
            class Result:
                returncode = 0
                stdout = json.dumps({
                    "features": [0.5] * 19,
                    "heuristic": {"label": "deep_sub_dominant", "confidence": 0.8},
                })
                stderr = ""
            def fake_decode(src, dst, ffmpeg):
                dst.write_bytes(b"decoded wav")
            with patch("tools.model_training.prepare_unlabelled_dataset.decode_to_wav", side_effect=fake_decode), \
                 patch("subprocess.run", return_value=Result()):
                summary = prepare(lock, root, Path("extractor"), root / "out.jsonl")
            row = json.loads((root / "out.jsonl").read_text().splitlines()[0])
            self.assertEqual(summary["records"], 1)
            self.assertEqual(summary["bass_labels_created"], 0)
            self.assertEqual(row["targets"]["bass_character"], None)
            self.assertEqual(row["weak_sources"], {})
            self.assertEqual(row["heuristic"]["label"], "deep_sub_dominant")
            self.assertEqual(row["provenance"]["audio_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())

    def test_quarantines_only_explicit_short_audio_ineligibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "short.wav"
            source.write_bytes(b"short audio")
            lock = root / "manifest.lock.jsonl"
            lock.write_text(json.dumps({
                "id": "short-1", "track_group_id": "track-short",
                "source_batch_run_id": "batch-001", "audio_file": "short.wav",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "license": "CC0-1.0", "source": "fixture", "attribution": "creator",
            }) + "\n")
            class Result:
                returncode = 1
                stdout = ""
                stderr = "WAV feature extraction failed: INELIGIBLE_AUDIO:duration_below_5_seconds"
            def fake_decode(src, dst, ffmpeg):
                dst.write_bytes(b"decoded wav")
            quarantine = root / "quarantine.jsonl"
            with patch("tools.model_training.prepare_unlabelled_dataset.decode_to_wav", side_effect=fake_decode), \
                 patch("subprocess.run", return_value=Result()):
                with self.assertRaisesRegex(ValueError, "no eligible unlabelled audio records"):
                    prepare(lock, root, Path("extractor"), root / "out.jsonl",
                            quarantine_output=quarantine)
            item = json.loads(quarantine.read_text().splitlines()[0])
            self.assertEqual(item["record_id"], "short-1")
            self.assertEqual(item["source_batch_run_id"], "batch-001")
            self.assertEqual(item["reason"], "duration_below_5_seconds")

    def test_unclassified_extractor_failure_remains_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "bad.wav"
            source.write_bytes(b"bad audio")
            lock = root / "manifest.lock.jsonl"
            lock.write_text(json.dumps({
                "id": "bad-1", "track_group_id": "track-bad",
                "audio_file": "bad.wav",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "license": "CC0-1.0", "source": "fixture", "attribution": "creator",
            }) + "\n")
            class Result:
                returncode = 1
                stdout = ""
                stderr = "WAV feature extraction failed: unsupported WAV format"
            def fake_decode(src, dst, ffmpeg):
                dst.write_bytes(b"decoded wav")
            with patch("tools.model_training.prepare_unlabelled_dataset.decode_to_wav", side_effect=fake_decode), \
                 patch("subprocess.run", return_value=Result()):
                with self.assertRaisesRegex(ValueError, "native feature extraction failed"):
                    prepare(lock, root, Path("extractor"), root / "out.jsonl")

    def test_quarantines_corrupt_media_decode_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "broken.mp3"
            source.write_bytes(b"broken media bytes")
            lock = root / "manifest.lock.jsonl"
            lock.write_text(json.dumps({
                "id": "broken-1", "track_group_id": "track-broken",
                "source_batch_run_id": "batch-002", "audio_file": "broken.mp3",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "license": "CC0-1.0", "source": "fixture", "attribution": "creator",
            }) + "\n")
            quarantine = root / "quarantine.jsonl"
            with patch("tools.model_training.prepare_unlabelled_dataset.decode_to_wav",
                       side_effect=CorruptAudioError("ffmpeg rejected corrupt media")):
                with self.assertRaisesRegex(ValueError, "no eligible unlabelled audio records"):
                    prepare(lock, root, Path("extractor"), root / "out.jsonl",
                            quarantine_output=quarantine)
            item = json.loads(quarantine.read_text().splitlines()[0])
            self.assertEqual(item["record_id"], "broken-1")
            self.assertEqual(item["source_batch_run_id"], "batch-002")
            self.assertEqual(item["reason"], "corrupt_or_undecodable_media")

    def test_decode_environment_failures_are_not_quarantined(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "audio.mp3"
            source.write_bytes(b"not important")
            with patch("tools.model_training.prepare_unlabelled_dataset.subprocess.run",
                       side_effect=FileNotFoundError("ffmpeg executable missing")):
                with self.assertRaisesRegex(FileNotFoundError, "ffmpeg executable missing"):
                    decode_to_wav(source, Path(tmp) / "decoded.wav", "ffmpeg")

    def test_only_known_ffmpeg_media_errors_are_classified_as_corrupt(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "audio.mp3"
            source.write_bytes(b"not important")
            with patch("tools.model_training.prepare_unlabelled_dataset.subprocess.run",
                       side_effect=subprocess.CalledProcessError(
                           1, ["ffmpeg"], stderr=b"Invalid data found when processing input")):
                with self.assertRaisesRegex(CorruptAudioError, "corrupt/undecodable"):
                    decode_to_wav(source, Path(tmp) / "decoded.wav", "ffmpeg")
            with patch("tools.model_training.prepare_unlabelled_dataset.subprocess.run",
                       side_effect=subprocess.CalledProcessError(
                           1, ["ffmpeg"], stderr=b"Permission denied")):
                with self.assertRaises(subprocess.CalledProcessError):
                    decode_to_wav(source, Path(tmp) / "decoded.wav", "ffmpeg")

    def test_mixed_quality_batch_keeps_valid_audio_and_quarantines_bad_records(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = []
            for record_id, filename, group in (
                ("valid-1", "valid.mp3", "track-valid"),
                ("short-1", "short.mp3", "track-short"),
                ("corrupt-1", "corrupt.mp3", "track-corrupt"),
            ):
                source = root / filename
                source.write_bytes((record_id + " bytes").encode())
                rows.append({
                    "id": record_id, "track_group_id": group,
                    "split_group_id": "artist-fixture", "audio_file": filename,
                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                    "license": "CC0-1.0", "source": "fixture",
                    "attribution": "synthetic test fixture",
                    "source_batch_run_id": "mixed-fixture",
                })
            lock = root / "manifest.lock.jsonl"
            lock.write_text("".join(json.dumps(row) + "\n" for row in rows))
            quarantine = root / "quarantine.jsonl"
            decoded_sources = {}
            def fake_decode(source, destination, ffmpeg):
                if source.name == "corrupt.mp3":
                    raise CorruptAudioError("Invalid data found when processing input")
                destination.write_bytes(b"decoded wav")
                decoded_sources[str(destination)] = source.name
            def fake_run(command, **kwargs):
                class Result:
                    returncode = 0
                    stdout = json.dumps({"features": [0.5] * 19})
                    stderr = ""
                result = Result()
                if command[0] == "extractor" and decoded_sources[command[1]] == "short.mp3":
                    result.returncode = 1
                    result.stdout = ""
                    result.stderr = "INELIGIBLE_AUDIO:duration_below_5_seconds"
                return result
            with patch("tools.model_training.prepare_unlabelled_dataset.decode_to_wav", side_effect=fake_decode), \
                 patch("tools.model_training.prepare_unlabelled_dataset.subprocess.run", side_effect=fake_run):
                summary = prepare(lock, root, Path("extractor"), root / "features.jsonl",
                                  quarantine_output=quarantine)
            features = [json.loads(line) for line in (root / "features.jsonl").read_text().splitlines()]
            quarantined = [json.loads(line) for line in quarantine.read_text().splitlines()]
            self.assertEqual(summary["accepted_records"], 1)
            self.assertEqual(summary["quarantined_records"], 2)
            self.assertEqual([row["record_id"] for row in features], ["valid-1"])
            self.assertEqual({row["reason"] for row in quarantined}, {
                "duration_below_5_seconds", "corrupt_or_undecodable_media",
            })
            self.assertEqual(features[0]["split_group_id"], "artist-fixture")
            self.assertEqual(features[0]["targets"]["bass_character"], None)

    def test_rejects_bad_checksum_and_unapproved_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "track.wav"
            source.write_bytes(b"audio")
            base = {
                "id": "record-1", "track_group_id": "track-1",
                "audio_file": "track.wav", "sha256": "0" * 64,
                "license": "CC-BY-NC-4.0", "source": "dataset",
                "attribution": "creator",
            }
            lock = root / "lock.jsonl"
            lock.write_text(json.dumps(base) + "\n")
            with self.assertRaisesRegex(ValueError, "license not allowlisted"):
                prepare(lock, root, Path("extractor"), root / "out.jsonl")

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root.parent / "outside.wav"
            outside.write_bytes(b"audio")
            try:
                row = {
                    "id": "record-1", "track_group_id": "track-1",
                    "audio_file": "../outside.wav",
                    "sha256": hashlib.sha256(b"audio").hexdigest(),
                    "license": "CC0-1.0", "source": "dataset",
                    "attribution": "creator",
                }
                lock = root / "lock.jsonl"
                lock.write_text(json.dumps(row) + "\n")
                with self.assertRaisesRegex(ValueError, "escapes cache"):
                    prepare(lock, root, Path("extractor"), root / "out.jsonl")
            finally:
                outside.unlink(missing_ok=True)


    def test_schema_v2_extraction_requests_and_preserves_23_features(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "audio.wav"
            source.write_bytes(b"fixture audio")
            lock = root / "manifest.lock.jsonl"
            lock.write_text(json.dumps({
                "id": "v2-record", "track_group_id": "track-v2",
                "audio_file": "audio.wav",
                "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "license": "CC0-1.0", "source": "fixture",
                "attribution": "fixture creator",
            }) + "\n")
            class Result:
                returncode = 0
                stdout = json.dumps({"features": [0.25] * 23})
                stderr = ""
            def fake_decode(src, dst, ffmpeg):
                dst.write_bytes(b"decoded wav")
            commands = []
            def fake_run(command, **kwargs):
                commands.append(command)
                return Result()
            with patch("tools.model_training.prepare_unlabelled_dataset.decode_to_wav",
                       side_effect=fake_decode), \
                 patch("tools.model_training.prepare_unlabelled_dataset.subprocess.run",
                       side_effect=fake_run):
                summary = prepare(lock, root, Path("extractor"),
                                  root / "v2.jsonl", schema_version=2)
            row = json.loads((root / "v2.jsonl").read_text().splitlines()[0])
            self.assertEqual(commands[0][-2:], ["--schema-version", "2"])
            self.assertEqual(row["feature_schema_version"], 2)
            self.assertEqual(len(row["features"]), 23)
            self.assertEqual(summary["feature_schema_version"], 2)
            self.assertEqual(summary["feature_count"], 23)
            self.assertEqual(row["targets"]["bass_character"], None)


if __name__ == "__main__":
    unittest.main()
