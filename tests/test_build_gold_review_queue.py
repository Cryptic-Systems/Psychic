import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.build_gold_review_queue import build_queue, load_rows


def row(record_id, tier=None, label=None, split="train"):
    target = None if tier is None else {
        "tier": tier, "label": label, "confidence": 0.6, "source": "metadata"
    }
    return {
        "record_id": record_id,
        "split": split,
        "targets": {"bass_character": target},
        "provenance": {
            "track_id": record_id.removeprefix("fma:"),
            "title": "Track " + record_id,
            "artist": "Artist",
            "original_page": "https://example.org/" + record_id,\n            "preview_url": "https://media.example/preview.mp3",
            "license": "CC-BY-4.0",
        },
    }


class GoldReviewQueueTests(unittest.TestCase):
    def test_queue_is_blinded_and_does_not_prefill_gold(self):
        rows = [
            row("fma:1", "gold", "deep_sub_dominant"),
            row("fma:2", "silver", "upper_bass_dominant", "validation"),
            row("fma:3", None, None, "test"),
        ]
        queue, report = build_queue(rows)
        self.assertEqual(len(queue), 2)
        self.assertTrue(report["queue_is_blinded"])
        self.assertFalse(report["gold_labels_prefilled"])
        self.assertTrue(report["silver_is_not_ground_truth"])
        self.assertNotIn("silver_hint", queue[0])
        self.assertTrue(all(item["gold_label"] is None for item in queue))
        self.assertEqual({item["split"] for item in queue}, {"validation", "test"})\n        self.assertTrue(all(item["audio_preview_url"] == "https://media.example/preview.mp3" for item in queue))

    def test_hints_are_explicit_opt_in_and_existing_gold_is_excluded(self):
        queue, report = build_queue([
            row("fma:1", "gold", "deep_sub_dominant"),
            row("fma:2", "silver", "upper_bass_dominant"),
        ], include_silver_hints=True)
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["silver_hint"]["label"], "upper_bass_dominant")
        self.assertFalse(report["queue_is_blinded"])

    def test_limit_and_duplicate_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.jsonl"
            path.write_text(
                json.dumps(row("fma:1")) + "\n" +
                json.dumps(row("fma:1")) + "\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_rows(path)
        queue, _ = build_queue([row(f"fma:{i}") for i in range(5)], limit=2)
        self.assertEqual(len(queue), 2)

    def test_unapproved_license_is_rejected(self):
        invalid = row("fma:1")
        invalid["provenance"]["license"] = "CC-BY-NC-4.0"
        with self.assertRaisesRegex(ValueError, "unapproved"):
            build_queue([invalid])


if __name__ == "__main__":
    unittest.main()
