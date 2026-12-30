import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.integrate_shared_audio_unlabelled_pool import integrate


def row(record_id, track_id, group, split="train", target=None):
    return {
        "record_id": record_id, "track_group_id": track_id,
        "split_group_id": group, "split": split,
        "features": [0.5] * 19,
        "targets": {"bass_character": target},
        "provenance": {
            "source": "fixture", "license": "CC0-1.0",
            "attribution": "Fixture artist", "audio_sha256": "a" * 64,
        },
    }


class SharedPoolIntegrationTests(unittest.TestCase):
    def test_appends_unlabelled_rows_and_preserves_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = row("base-1", "base-track", "artist:base")
            pool = [
                row("shared-1", "shared-track-1", "artist:shared", "train"),
                row("shared-2", "shared-track-2", "artist:shared", "train"),
                row("shared-3", "shared-track-3", "artist:validation", "validation"),
            ]
            (root / "base.jsonl").write_text(json.dumps(base) + "\n")
            (root / "pool.jsonl").write_text("".join(json.dumps(x) + "\n" for x in pool))
            report = integrate(root / "base.jsonl", root / "pool.jsonl",
                               root / "out.jsonl", root / "report.json")
            rows = [json.loads(x) for x in (root / "out.jsonl").read_text().splitlines()]
            self.assertEqual(len(rows), 4)
            self.assertEqual(report["shared_pool_records"], 3)
            self.assertEqual(report["shared_bass_labels_created"], 0)
            self.assertEqual(report["shared_records_available_to_semantic_pu_training"], 2)
            self.assertTrue(report["validation_test_shared_rows_remain_unlabelled"])
            self.assertIsNone(rows[-1]["targets"]["bass_character"])

    def test_rejects_split_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base.jsonl").write_text(json.dumps(row("base", "base", "artist:x", "train")) + "\n")
            (root / "pool.jsonl").write_text(json.dumps(row("new", "new", "artist:x", "test")) + "\n")
            with self.assertRaisesRegex(ValueError, "split leakage"):
                integrate(root / "base.jsonl", root / "pool.jsonl", root / "out.jsonl", root / "report.json")

    def test_rejects_prelabelled_shared_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base.jsonl").write_text("")
            (root / "pool.jsonl").write_text(json.dumps(row(
                "new", "new", "artist:new",
                target={"label": "deep_sub_dominant", "tier": "silver", "confidence": 0.8}
            )) + "\n")
            with self.assertRaisesRegex(ValueError, "must remain bass-unlabelled"):
                integrate(root / "base.jsonl", root / "pool.jsonl", root / "out.jsonl", root / "report.json")

    def test_rejects_duplicate_source_track_and_bad_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base.jsonl").write_text(json.dumps(row("base", "same-track", "artist:base")) + "\n")
            (root / "pool.jsonl").write_text(json.dumps(row("new", "same-track", "artist:new")) + "\n")
            with self.assertRaisesRegex(ValueError, "duplicates corpus track_group_id"):
                integrate(root / "base.jsonl", root / "pool.jsonl", root / "out.jsonl", root / "report.json")


if __name__ == "__main__":
    unittest.main()
