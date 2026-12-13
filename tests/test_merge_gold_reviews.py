import unittest

from tools.model_training.merge_gold_reviews import merge_reviews


LABELS = ("deep_sub_dominant", "upper_bass_dominant", "transient_weighted", "broad_or_balanced", "indeterminate")


def source_row(record_id="r1", split="train", tier="silver"):
    target = {"label": "deep_sub_dominant", "tier": "silver", "confidence": 0.6}
    if tier == "gold":
        target = {"label": "broad_or_balanced", "tier": "gold", "confidence": 1.0}
    return {
        "record_id": record_id,
        "split": split,
        "provenance": {"license": "CC-BY-4.0", "track_id": record_id},
        "targets": {"bass_character": target},
    }


def review(row, label="upper_bass_dominant", reviewer="reviewer-a", when="2026-12-13T12:00:00Z"):
    import hashlib
    return {
        "review_id": "review:" + hashlib.sha256(row["record_id"].encode()).hexdigest()[:16],
        "record_id": row["record_id"],
        "license": row["provenance"]["license"],
        "split": row["split"],
        "review_task": "bass_character",
        "gold_label": label,
        "reviewer_id": reviewer,
        "reviewed_at": when,
        "confidence": 0.82,
        "rationale": "Consistent low-frequency character across the recording.",
    }


class MergeGoldReviewsTests(unittest.TestCase):
    def test_review_becomes_gold_and_split_is_unchanged(self):
        row = source_row()
        merged, report = merge_reviews([row], [review(row)])
        target = merged[0]["targets"]["bass_character"]
        self.assertEqual(target["tier"], "gold")
        self.assertEqual(target["source"], "human_review")
        self.assertEqual(target["reviewer_id"], "reviewer-a")
        self.assertEqual(target["confidence"], 0.82)
        self.assertIn("Consistent", target["rationale"])
        self.assertEqual(merged[0]["split"], "train")
        self.assertEqual(report["new_gold_records"], 1)
        self.assertFalse(report["splits_changed"])
        self.assertFalse(report["silver_promoted_to_gold"])

    def test_indeterminate_is_a_valid_human_label(self):
        row = source_row()
        merged, report = merge_reviews([row], [review(row, label="indeterminate")])
        self.assertEqual(merged[0]["targets"]["bass_character"]["label"], "indeterminate")
        self.assertEqual(report["new_gold_counts_by_class"]["indeterminate"], 1)

    def test_existing_gold_is_never_overwritten(self):
        row = source_row(tier="gold")
        with self.assertRaisesRegex(ValueError, "immutable"):
            merge_reviews([row], [review(row)])

    def test_duplicate_reviews_rejected(self):
        row = source_row()
        item = review(row)
        with self.assertRaisesRegex(ValueError, "duplicate review"):
            merge_reviews([row], [item, item])

    def test_unknown_record_rejected(self):
        row = source_row()
        item = review(row)
        item["record_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "unknown record_id"):
            merge_reviews([row], [item])

    def test_split_tampering_rejected(self):
        row = source_row()
        item = review(row)
        item["split"] = "test"
        with self.assertRaisesRegex(ValueError, "split"):
            merge_reviews([row], [item])

    def test_license_tampering_rejected(self):
        row = source_row()
        item = review(row)
        item["license"] = "CC0-1.0"
        with self.assertRaisesRegex(ValueError, "license"):
            merge_reviews([row], [item])

    def test_gold_requires_reviewer_and_timestamp(self):
        row = source_row()
        item = review(row, reviewer=None, when=None)
        with self.assertRaisesRegex(ValueError, "requires reviewer_id"):
            merge_reviews([row], [item])

    def test_timestamp_must_be_timezone_aware(self):
        row = source_row()
        item = review(row, when="2026-12-13T12:00:00")
        with self.assertRaisesRegex(ValueError, "timezone"):
            merge_reviews([row], [item])

    def test_confidence_must_be_in_range(self):
        row = source_row()
        item = review(row)
        item["confidence"] = 1.1
        with self.assertRaisesRegex(ValueError, "confidence"):
            merge_reviews([row], [item])

    def test_abstention_is_recorded_without_changing_silver(self):
        row = source_row()
        item = review(row, label=None)
        merged, report = merge_reviews([row], [item])
        self.assertEqual(merged[0]["targets"]["bass_character"]["tier"], "silver")
        self.assertEqual(report["abstained_reviews"], 1)
        self.assertEqual(report["new_gold_records"], 0)

    def test_pending_review_is_not_promoted(self):
        row = source_row()
        item = review(row, label=None, reviewer=None, when=None)
        merged, report = merge_reviews([row], [item])
        self.assertEqual(merged[0]["targets"]["bass_character"]["tier"], "silver")
        self.assertEqual(report["pending_reviews"], 1)

    def test_unsupported_label_rejected(self):
        row = source_row()
        item = review(row, label="rock")
        with self.assertRaisesRegex(ValueError, "unsupported gold label"):
            merge_reviews([row], [item])

    def test_unapproved_source_license_rejected(self):
        row = source_row()
        row["provenance"]["license"] = "CC-BY-NC-4.0"
        item = review(row)
        with self.assertRaisesRegex(ValueError, "not approved"):
            merge_reviews([row], [item])


if __name__ == "__main__":
    unittest.main()
