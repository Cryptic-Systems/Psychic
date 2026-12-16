import unittest

from tools.model_training.import_gold_reviews import import_reviews


def corpus_row(record_id, artist, title, split="train", label="upper_bass_dominant"):
    return {
        "record_id": record_id, "track_group_id": record_id,
        "split_group_id": "artist:" + artist.casefold(), "split": split,
        "features": [0.5] * 19,
        "targets": {"bass_character": {
            "label": label, "tier": "silver", "confidence": 0.8,
            "source": "autonomous_dsp_heuristic",
        }},
        "provenance": {
            "source": "Uncommon Ear", "track_id": record_id,
            "artist": artist, "title": title, "license": "CC0-1.0",
            "license_status": "verified", "commercial_use": True,
            "attribution_required": False, "share_alike": False,
            "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
            "license_source_url": "https://example.org/track",
        },
    }


def review(row, label="broad_or_balanced"):
    return {
        "record_id": row["record_id"], "track_id": row["provenance"]["track_id"],
        "artist": row["provenance"]["artist"], "title": row["provenance"]["title"],
        "license": "CC0-1.0", "split": row["split"],
        "review_task": "bass_character", "license_decision": "accepted", "gold_label": label,
        "review_id": "review:" + row["record_id"], "reviewer_id": "reviewer",
        "reviewed_at": "2026-12-15T10:00:00Z", "confidence": 0.8,
        "rationale": "",
    }


class GoldReviewImportTests(unittest.TestCase):
    def test_promotes_human_label_and_preserves_split(self):
        row = corpus_row("ue:1", "artist", "track", "test")
        merged, report = import_reviews([], [row], [review(row)])
        target = merged[0]["targets"]["bass_character"]
        self.assertEqual(target["tier"], "gold")
        self.assertEqual(target["source"], "human_annotation")
        self.assertEqual(target["label"], "broad_or_balanced")
        self.assertEqual(merged[0]["split"], "test")
        self.assertEqual(report["reviews_imported"], 1)
        self.assertEqual(report["split_counts"]["test"], 1)

    def test_indeterminate_is_preserved_as_gold(self):
        row = corpus_row("ue:2", "artist", "track")
        merged, report = import_reviews([], [row], [review(row, "indeterminate")])
        self.assertEqual(merged[0]["targets"]["bass_character"]["label"], "indeterminate")
        self.assertEqual(report["gold_indeterminate_preserved"], 1)

    def test_existing_gold_cannot_be_overwritten_by_indeterminate(self):
        row = corpus_row("ue:gold", "artist", "track")
        row["targets"]["bass_character"] = {
            "label": "deep_sub_dominant", "tier": "gold",
            "confidence": 1.0, "source": "human_annotation",
        }
        with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
            import_reviews([], [row], [review(row, "indeterminate")])

    def test_mismatched_split_is_rejected(self):
        row = corpus_row("ue:3", "artist", "track", "train")
        item = review(row)
        item["split"] = "test"
        with self.assertRaisesRegex(ValueError, "split mismatch"):
            import_reviews([], [row], [item])

    def test_duplicate_reviews_are_rejected(self):
        row = corpus_row("ue:4", "artist", "track")
        with self.assertRaisesRegex(ValueError, "duplicate review"):
            import_reviews([], [row], [review(row), review(row)])

    def test_unaccepted_licence_is_rejected(self):
        row = corpus_row("ue:6", "artist", "track")
        item = review(row)
        item["license_decision"] = "needs_verification"
        with self.assertRaisesRegex(ValueError, "licence must be explicitly accepted"):
            import_reviews([], [row], [item])

    def test_unverified_track_licence_is_rejected(self):
        row = corpus_row("ue:7", "artist", "track")
        row["provenance"]["license_status"] = "not_supplied"
        with self.assertRaisesRegex(ValueError, "track-level licence verification"):
            import_reviews([], [row], [review(row)])


    def test_noncanonical_license_url_is_rejected(self):
        row = corpus_row("ue:8", "artist", "track")
        row["provenance"]["license_url"] = "https://example.org/license"
        with self.assertRaisesRegex(ValueError, "canonical licence"):
            import_reviews([], [row], [review(row)])

    def test_missing_attribution_term_is_rejected(self):
        row = corpus_row("ue:9", "artist", "track")
        del row["provenance"]["attribution_required"]
        with self.assertRaisesRegex(ValueError, "terms do not match"):
            import_reviews([], [row], [review(row)])

    def test_cc_by_requires_attribution(self):
        row = corpus_row("fma:1", "artist", "track")
        provenance = row["provenance"]
        provenance.update({
            "license": "CC-BY-4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "attribution_required": True,
            "license_status": "catalogue_verified",
        })
        item = review(row)
        item["license"] = "CC-BY-4.0"
        merged, _ = import_reviews([], [row], [item])
        self.assertEqual(merged[0]["provenance"]["license"], "CC-BY-4.0")

    def test_unknown_record_is_rejected(self):
        row = corpus_row("ue:5", "artist", "track")
        item = review(row)
        item["record_id"] = "missing"
        with self.assertRaisesRegex(ValueError, "unknown record_id"):
            import_reviews([], [row], [item])


if __name__ == "__main__":
    unittest.main()
