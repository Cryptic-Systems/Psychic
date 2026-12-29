import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.model_training.fetch_audio_resources import fetch_manifest, validate_manifest, _validate_public_https_url


def item(**overrides):
    payload = b"psychic-test-audio"
    row = {
        "id": "sample-001",
        "track_group_id": "track-001",
        "url": "https://datasets.example.org/sample.wav",
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "license": "CC-BY-4.0",
        "source": "test dataset",
        "attribution": "Test Creator",
    }
    row.update(overrides)
    return row, payload


class FakeOpener:
    def __init__(self, response):
        self.response = response

    def open(self, _request, timeout=60):
        return self.response


class AudioResourceFetcherTests(unittest.TestCase):
    def test_accepts_explicit_commercially_compatible_license(self):
        row, _ = item()
        self.assertEqual(validate_manifest([row]), [])

    def test_rejects_noncommercial_unknown_or_sampling_license(self):
        for license_id in ("CC-BY-NC-4.0", "CC-BY-ND-4.0", "CC-Sampling+",
                           "unknown", "CC-BY-SA-4.0"):
            row, _ = item(license=license_id)
            self.assertTrue(any("allowlist" in error for error in validate_manifest([row])))

    def test_rejects_http_and_duplicate_ids(self):
        row, _ = item(url="http://datasets.example.org/sample.wav")
        duplicate, _ = item(track_group_id="track-002")
        errors = validate_manifest([row, duplicate])
        self.assertTrue(any("HTTPS" in error for error in errors))
        self.assertTrue(any("duplicate id" in error for error in errors))

    def test_download_checks_size_and_sha256_and_writes_provenance_lock(self):
        row, payload = item()
        class Response:
            def __enter__(self): return self
            def __exit__(self, *_): return False
            def read(self, _size=-1):
                nonlocal payload
                data, payload = payload, b""
                return data
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            output = Path(directory) / "cache"
            manifest.write_text(json.dumps([row]), encoding="utf-8")
            with patch("tools.model_training.fetch_audio_resources._validate_public_https_url"), \
                 patch("urllib.request.build_opener", return_value=FakeOpener(Response())):
                result = fetch_manifest(manifest, output, 1.0)
            self.assertEqual(result["assets"], 1)
            lock = (output / "manifest.lock.jsonl").read_text(encoding="utf-8")
            self.assertIn('"license": "CC-BY-4.0"', lock)
            audio = output / "audio" / "sample-001.wav"
            self.assertTrue(audio.exists())
            self.assertEqual(hashlib.sha256(audio.read_bytes()).hexdigest(), row["sha256"])

    def test_rejects_hash_mismatch_and_removes_partial_file(self):
        row, payload = item(sha256="0" * 64)
        class Response:
            def __enter__(self): return self
            def __exit__(self, *_): return False
            def read(self, _size=-1):
                nonlocal payload
                data, payload = payload, b""
                return data
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            output = Path(directory) / "cache"
            manifest.write_text(json.dumps([row]), encoding="utf-8")
            with patch("tools.model_training.fetch_audio_resources._validate_public_https_url"), \
                 patch("urllib.request.build_opener", return_value=FakeOpener(Response())):
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    fetch_manifest(manifest, output, 1.0)
            self.assertFalse((output / "audio" / "sample-001.wav").exists())

    def test_rejects_loopback_destination_even_over_https(self):
        with self.assertRaisesRegex(ValueError, "non-public IP"):
            _validate_public_https_url("https://127.0.0.1/audio.wav")

    def test_total_size_budget_is_enforced_before_download(self):
        row, _ = item(bytes=1024**3 + 1)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            manifest.write_text(json.dumps([row]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "over total limit"):
                fetch_manifest(manifest, Path(directory) / "cache", 1.0)


if __name__ == "__main__":
    unittest.main()
