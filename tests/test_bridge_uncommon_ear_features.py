import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.bridge_uncommon_ear_features import build


class UncommonEarBridgeTests(unittest.TestCase):
    def test_preserves_verified_license_split_and_silver_only_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = {
                "records": [{
                    "track_id": "uncommon-ear:abc",
                    "artist": "Artist",
                    "title": "Track",
                    "features": [0.2] * 19,
                    "heuristic": {"label": "deep_sub_dominant", "confidence": 0.8},
                    "split": "test",
                    "split_group_id": "artist:hash",
                    "audio_sha256": "a" * 64,
                    "provenance": {
                        "license": "CC0-1.0",
                        "license_status": "verified",
                        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
                        "catalog_page": "https://uncommonear.com/t/abc",
                        "source_page": "https://example.org/source",
                    },
                }]
            }
            metadata = [{
                "track_id": "uncommon-ear:abc", "artist": "Artist",
                "title": "Track", "description": "deep sub-bass drones",
                "tags": ["ominous"], "genre_tags": ["ambient"],
                "attribution": "Track by Artist (CC0 1.0)", "preview_url": "https://media.example/preview.mp3",
            }]
            (root / "features.json").write_text(json.dumps(feature))
            (root / "metadata.jsonl").write_text(json.dumps(metadata[0]) + "\n")
            report = build(root / "features.json", root / "metadata.jsonl",
                           root / "out.jsonl", root / "report.json")
            row = json.loads((root / "out.jsonl").read_text())
            self.assertEqual(report["records_written"], 1)
            self.assertEqual(row["split"], "test")
            self.assertEqual(row["split_group_id"], "artist:hash")\n            self.assertEqual(row["provenance"]["preview_url"], "https://media.example/preview.mp3")
            self.assertEqual(row["targets"]["bass_character"]["tier"], "silver")
            self.assertEqual(row["targets"]["bass_character"]["source"],
                             "explicit_metadata_rule")
            self.assertEqual(report["gold_labels_created"], 0)

    def test_rejects_unverified_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feature = {"records": [{
                "track_id": "uncommon-ear:abc", "artist": "Artist",
                "features": [0.2] * 19, "split": "train",
                "provenance": {"license": "CC0-1.0", "license_status": "listed"},
            }]}
            metadata = {"track_id": "uncommon-ear:abc", "artist": "Artist",
                        "tags": [], "genre_tags": []}
            (root / "features.json").write_text(json.dumps(feature))
            (root / "metadata.jsonl").write_text(json.dumps(metadata) + "\n")
            report = build(root / "features.json", root / "metadata.jsonl",
                           root / "out.jsonl", root / "report.json")
            self.assertEqual(report["records_written"], 0)
            self.assertEqual(report["rejected"]["license_not_individually_verified_cc0"], 1)


if __name__ == "__main__":
    unittest.main()
