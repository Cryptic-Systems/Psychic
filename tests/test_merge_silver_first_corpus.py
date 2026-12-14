import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.merge_silver_first_corpus import merge


def make_row(track, artist, split, license_id="CC-BY-4.0", target=None):
    return {
        "record_id": f"fma:{track}",
        "track_group_id": track,
        "split_group_id": f"artist:{artist.casefold()}",
        "split": split,
        "targets": {"bass_character": target},
        "provenance": {
            "track_id": track, "artist": artist, "license": license_id,
        },
    }


class SilverFirstMergeTests(unittest.TestCase):
    def test_quarantines_entire_unresolved_artist_and_preserves_other_gold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = [
                make_row("1", "Artist A", "train",
                         target={"label": "deep_sub_dominant", "tier": "gold", "confidence": 0.9}),
                make_row("245388", "Maarten Schellekens", "test",
                         target={"label": "deep_sub_dominant", "tier": "gold", "confidence": 0.8}),
                make_row("246639", "Maarten Schellekens", "test"),
            ]
            new = [make_row("2", "Artist B", "train",
                            target={"label": "deep_sub_dominant", "tier": "silver", "confidence": 0.6})]
            base_path, new_path = root / "base.jsonl", root / "new.jsonl"
            base_path.write_text("".join(json.dumps(x) + "\n" for x in base))
            new_path.write_text("".join(json.dumps(x) + "\n" for x in new))
            report = merge(base_path, new_path, root / "merged.jsonl", root / "report.json")
            rows = [json.loads(x) for x in (root / "merged.jsonl").read_text().splitlines()]
            self.assertEqual({x["record_id"] for x in rows}, {"fma:1", "fma:2"})
            self.assertEqual(report["base_rows_before_quarantine"], 3)
            self.assertEqual(report["base_rows_after_quarantine"], 1)
            self.assertEqual(report["quarantined_rows_by_reason"]["artist_license_reconciliation_pending"], 2)
            self.assertEqual(report["gold_bass_counts"], {"deep_sub_dominant": 1})
            self.assertEqual(report["silver_bass_counts"], {"deep_sub_dominant": 1})


    def test_adds_only_high_confidence_train_heuristics_as_low_tier_silver(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = [
                make_row("252698", "Universfield", "train"),
                make_row("3", "Artist C", "validation"),
                make_row("4", "Artist D", "train"),
            ]
            (root / "base.jsonl").write_text(
                "".join(json.dumps(x) + "\n" for x in base)
            )
            (root / "new.jsonl").write_text("")
            features = {
                "records": [
                    {"track_id": "252698", "heuristic": {
                        "label": "upper_bass_dominant", "confidence": 0.788}},
                    {"track_id": "3", "heuristic": {
                        "label": "deep_sub_dominant", "confidence": 0.99}},
                    {"track_id": "4", "heuristic": {
                        "label": "deep_sub_dominant", "confidence": 0.74}},
                ]
            }
            (root / "features.json").write_text(json.dumps(features))
            report = merge(
                root / "base.jsonl", root / "new.jsonl",
                root / "merged.jsonl", root / "report.json",
                root / "features.json", 0.75,
            )
            rows = [json.loads(x) for x in (root / "merged.jsonl").read_text().splitlines()]
            by_id = {x["provenance"]["track_id"]: x for x in rows}
            target = by_id["252698"]["targets"]["bass_character"]
            self.assertEqual(target["tier"], "silver")
            self.assertEqual(target["source"], "autonomous_dsp_heuristic")
            self.assertEqual(target["label"], "upper_bass_dominant")
            self.assertIsNone(by_id["3"]["targets"]["bass_character"])
            self.assertIsNone(by_id["4"]["targets"]["bass_character"])
            self.assertEqual(report["heuristic_silver_labels_added"], 1)

    def test_rejects_unapproved_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = [make_row("1", "Artist A", "train", "CC-BY-NC-4.0")]
            (root / "base.jsonl").write_text(json.dumps(base[0]) + "\n")
            (root / "new.jsonl").write_text("")
            with self.assertRaisesRegex(ValueError, "unapproved license"):
                merge(root / "base.jsonl", root / "new.jsonl",
                      root / "out.jsonl", root / "report.json")

    def test_rejects_new_gold_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "base.jsonl").write_text("")
            row = make_row("2", "Artist B", "train",
                           target={"label": "deep_sub_dominant", "tier": "gold", "confidence": 0.9})
            (root / "new.jsonl").write_text(json.dumps(row) + "\n")
            with self.assertRaisesRegex(ValueError, "must remain silver"):
                merge(root / "base.jsonl", root / "new.jsonl",
                      root / "out.jsonl", root / "report.json")

    def test_rejects_artist_split_leakage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = make_row("1", "Artist A", "train")
            new = make_row("2", "Artist A", "test",
                           target={"label": "deep_sub_dominant", "tier": "silver", "confidence": 0.6})
            (root / "base.jsonl").write_text(json.dumps(base) + "\n")
            (root / "new.jsonl").write_text(json.dumps(new) + "\n")
            with self.assertRaisesRegex(ValueError, "artist/split leakage"):
                merge(root / "base.jsonl", root / "new.jsonl",
                      root / "out.jsonl", root / "report.json")


if __name__ == "__main__":
    unittest.main()
