import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.export_bass_gold_review_queue import build_queue


LABELS = (
    "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced",
)


def make_row(index, *, gold=None, silver=None, heuristic=None, license_id="CC0-1.0"):
    target = None
    if gold:
        target = {"label": gold, "tier": "gold", "confidence": 1.0}
    elif silver:
        target = {"label": silver, "tier": "silver", "confidence": 0.6}
    return {
        "record_id": f"fma:{index}",
        "track_group_id": str(index),
        "split_group_id": f"artist:{index}",
        "heuristic": {"label": heuristic} if heuristic else None,
        "targets": {"bass_character": target},
        "provenance": {
            "track_id": str(index), "title": f"Track {index}",
            "artist": f"Artist {index}", "original_page": f"https://example.test/{index}",
            "license": license_id, "attribution": "CC0",
        },
    }


class BassGoldReviewQueueTests(unittest.TestCase):
    def test_excludes_gold_and_never_prefills_a_silver_or_heuristic_label(self):
        rows = [
            make_row(1, gold="broad_or_balanced"),
            make_row(2, silver="transient_weighted"),
            make_row(3, heuristic="deep_sub_dominant"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "corpus.jsonl"
            source.write_text("".join(json.dumps(row) + "\n" for row in rows))
            report = build_queue(source, root / "queue.jsonl", root / "queue.csv",
                                 root / "report.json")
            output = [json.loads(line) for line in (root / "queue.jsonl").read_text().splitlines()]
            self.assertEqual(report["gold_rows_excluded"], 1)
            self.assertEqual(len(output), 2)
            self.assertTrue(all(item["bass_character"] == "" for item in output))
            self.assertTrue(all(item["review_status"] == "pending" for item in output))
            self.assertTrue(all("heuristic" not in item for item in output))
            self.assertTrue(all("targets" not in item for item in output))

    def test_excludes_non_allowlisted_license(self):
        rows = [make_row(1), make_row(2, license_id="CC-BY-NC-4.0")]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "corpus.jsonl"
            source.write_text("".join(json.dumps(row) + "\n" for row in rows))
            report = build_queue(source, root / "queue.jsonl", root / "queue.csv",
                                 root / "report.json")
            self.assertEqual(report["pending_human_review_rows"], 1)
            self.assertEqual(report["non_allowlisted_rows_excluded"], 1)

    def test_queue_order_is_deterministic_and_review_template_has_required_fields(self):
        rows = [
            make_row(1, gold="broad_or_balanced"),
            make_row(2, gold="broad_or_balanced"),
            make_row(3, silver="deep_sub_dominant"),
            make_row(4, silver="broad_or_balanced"),
            make_row(5, heuristic="transient_weighted"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "corpus.jsonl"
            source.write_text("".join(json.dumps(row) + "\n" for row in rows))
            build_queue(source, root / "one.jsonl", root / "one.csv", root / "one.json")
            build_queue(source, root / "two.jsonl", root / "two.csv", root / "two.json")
            first = (root / "one.jsonl").read_text()
            self.assertEqual(first, (root / "two.jsonl").read_text())
            with (root / "one.csv").open(encoding="utf-8", newline="") as stream:
                csv_rows = list(csv.DictReader(stream))
            self.assertEqual(len(csv_rows), 3)
            self.assertIn("reviewer_id", csv_rows[0])
            self.assertIn("label_confidence", csv_rows[0])
            self.assertIn("original_page", csv_rows[0])


if __name__ == "__main__":
    unittest.main()
