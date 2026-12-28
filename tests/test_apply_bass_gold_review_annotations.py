import csv
import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.apply_bass_gold_review_annotations import apply_reviews


def corpus_row(track_id, target=None, license_id="CC0-1.0"):
    return {
        "record_id": f"fma:{track_id}",
        "track_group_id": str(track_id),
        "split_group_id": f"artist:{track_id}",
        "split": "train",
        "features": [0.5] * 19,
        "targets": {"bass_character": target},
        "provenance": {"track_id": str(track_id), "license": license_id},
    }


def write_reviews(path, rows):
    fields = ["track_id", "bass_character", "label_confidence",
              "review_status", "reviewer_id", "review_notes"]
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class ApplyBassGoldReviewAnnotationsTests(unittest.TestCase):
    def test_applies_only_completed_audio_reviews_and_preserves_pending(self):
        rows = [corpus_row(1), corpus_row(2)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus.jsonl"
            corpus.write_text("".join(json.dumps(row) + "\n" for row in rows))
            reviews = root / "reviews.csv"
            write_reviews(reviews, [
                {"track_id": "1", "bass_character": "transient_weighted",
                 "label_confidence": "0.9", "review_status": "reviewed",
                 "reviewer_id": "reviewer-a"},
                {"track_id": "2", "bass_character": "",
                 "label_confidence": "", "review_status": "pending",
                 "reviewer_id": ""},
            ])
            report = apply_reviews(corpus, reviews, root / "out.jsonl", root / "report.json")
            output = [json.loads(x) for x in (root / "out.jsonl").read_text().splitlines()]
            self.assertEqual(report["gold_annotations_applied"], 1)
            self.assertEqual(output[0]["targets"]["bass_character"]["tier"], "gold")
            self.assertEqual(output[0]["targets"]["bass_character"]["label"], "transient_weighted")
            self.assertIsNone(output[1]["targets"]["bass_character"])

    def test_refuses_to_overwrite_conflicting_gold(self):
        rows = [corpus_row(1, {"label": "deep_sub_dominant", "tier": "gold"})]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus.jsonl"
            corpus.write_text(json.dumps(rows[0]) + "\n")
            reviews = root / "reviews.csv"
            write_reviews(reviews, [{
                "track_id": "1", "bass_character": "upper_bass_dominant",
                "label_confidence": "1", "review_status": "adjudicated",
                "reviewer_id": "reviewer-a",
            }])
            with self.assertRaisesRegex(ValueError, "refusing to overwrite conflicting gold"):
                apply_reviews(corpus, reviews, root / "out.jsonl", root / "report.json")

    def test_rejects_invalid_license_and_missing_reviewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = root / "corpus.jsonl"
            corpus.write_text(json.dumps(corpus_row(1, license_id="CC-BY-NC-4.0")) + "\n")
            reviews = root / "reviews.csv"
            write_reviews(reviews, [{
                "track_id": "1", "bass_character": "broad_or_balanced",
                "label_confidence": "0.8", "review_status": "reviewed",
                "reviewer_id": "reviewer-a",
            }])
            with self.assertRaisesRegex(ValueError, "lacks allowlisted license"):
                apply_reviews(corpus, reviews, root / "out.jsonl", root / "report.json")


if __name__ == "__main__":
    unittest.main()
