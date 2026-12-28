import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.model_training.fetch_audio_resources import (
    _validate_public_https_url, derive_split_group_id, fetch_manifest, validate_manifest,
)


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


class AudioResourceFetcherTests(unittest.TestCase):
    def test_split_group_prefers_explicit_then_artist_then_album_then_track(self):
        base, _ = item()
        self.assertEqual(derive_split_group_id({**base, "artist": "Artist A"}), ("artist:artist a", "artist"))
        self.assertEqual(derive_split_group_id({**base, "album_id": "Album-9"}), ("album:album-9", "album"))
        self.assertEqual(derive_split_group_id({**base, "split_group_id": "curated:group"}), ("curated:group", "explicit"))
        self.assertEqual(
            derive_split_group_id({**base, "split_group_id": "track-001", "artist": "Artist A"}),
            ("artist:artist a", "artist"),
        )
        self.assertEqual(derive_split_group_id(base), ("track-001", "track_fallback"))

    def test_artist_group_is_stable_across_tracks_and_batches(self):
        first, _ = item(id="sample-a", track_group_id="track-a", artist="Same Artist")
        second, _ = item(id="sample-b", track_group_id="track-b", artist=" same artist ")
        self.assertEqual(derive_split_group_id(first)[0], derive_split_group_id(second)[0])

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
            with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]), \
                 patch("urllib.request.build_opener") as build_opener:
                build_opener.return_value.open.return_value = Response()
                result = fetch_manifest(manifest, output, 1.0)
            self.assertEqual(result["assets"], 1)
            lock = (output / "manifest.lock.jsonl").read_text(encoding="utf-8")
            self.assertIn('"license": "CC-BY-4.0"', lock)
            self.assertIn('"split_group_method": "track_fallback"', lock)
            report = json.loads((output / "acquisition-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["split_grouping"]["track_fallback"], 1)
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
            with patch("socket.getaddrinfo", return_value=[(2, 1, 6, "", ("93.184.216.34", 443))]), \
                 patch("urllib.request.build_opener") as build_opener:
                build_opener.return_value.open.return_value = Response()
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    fetch_manifest(manifest, output, 1.0)
            self.assertFalse((output / "audio" / "sample-001.wav").exists())
            report = json.loads((output / "acquisition-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["requested_assets"], 1)
            self.assertEqual(report["accepted_assets"], 0)
            self.assertEqual(report["rejected_assets"], 1)
            self.assertEqual(report["rejections"][0]["id"], "sample-001")
            self.assertIn("SHA-256 mismatch", report["rejections"][0]["reason"])

    def test_rejects_private_and_loopback_download_destinations(self):
        for url in ("https://127.0.0.1/audio.wav", "https://[::1]/audio.wav"):
            with self.assertRaisesRegex(ValueError, "non-public IP"):
                _validate_public_https_url(url)

    def test_rejects_hostname_resolving_to_private_address(self):
        with patch("socket.getaddrinfo", return_value=[
            (2, 1, 6, "", ("10.0.0.8", 443))
        ]):
            with self.assertRaisesRegex(ValueError, "non-public IP"):
                _validate_public_https_url("https://audio.example.org/track.wav")

    def test_rejects_nonstandard_https_port(self):
        with self.assertRaisesRegex(ValueError, "port 443"):
            _validate_public_https_url("https://audio.example.org:8443/track.wav")

    def test_total_size_budget_is_enforced_before_download(self):
        row, _ = item(bytes=1024**3 + 1)
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "manifest.json"
            manifest.write_text(json.dumps([row]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "over total limit"):
                fetch_manifest(manifest, Path(directory) / "cache", 1.0)


if __name__ == "__main__":
    unittest.main()
