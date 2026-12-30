import json
import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "model_training"))
from acoustic_feature_clustering import cluster_corpus


def row(record_id, split, group, features, target):
    return {
        "record_id": record_id,
        "split": split,
        "split_group_id": group,
        "feature_schema_version": 1,
        "features": features,
        "targets": {"bass_character": target},
        "weak_sources": {},
    }


class AcousticFeatureClusteringTests(unittest.TestCase):
    def test_train_only_fit_and_no_labels_created(self):
        rows = [
            row("a", "train", "artist-a", [0.0] * 19, "deep_sub_dominant"),
            row("b", "train", "artist-b", [0.1] * 19, None),
            row("c", "train", "artist-c", [0.9] * 19, None),
            row("d", "train", "artist-d", [1.0] * 19, "upper_bass_dominant"),
            row("e", "validation", "artist-e", [0.05] * 19, None),
            row("f", "test", "artist-f", [0.95] * 19, None),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output, report = root / "in.jsonl", root / "out.jsonl", root / "report.json"
            source.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
            summary = cluster_corpus(source, output, report, clusters=2)
            result = [json.loads(x) for x in output.read_text().splitlines()]
            self.assertFalse(summary["validation_test_used_for_fit"])
            self.assertEqual(summary["train_rows_fit"], 4)
            self.assertEqual(summary["bass_labels_created"], 0)
            self.assertEqual(summary["weak_sources_created"], 0)
            self.assertEqual([x["targets"] for x in result], [x["targets"] for x in rows])
            self.assertTrue(all("acoustic_cluster" in x for x in result))
            self.assertEqual(result[0]["acoustic_cluster"]["id"],
                             result[1]["acoustic_cluster"]["id"])
            self.assertEqual(result[2]["acoustic_cluster"]["id"],
                             result[3]["acoustic_cluster"]["id"])

    def test_rejects_split_group_leakage(self):
        rows = [
            row("a", "train", "same-artist", [0.0] * 19, None),
            row("b", "test", "same-artist", [1.0] * 19, None),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.jsonl"
            source.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "split-group leakage"):
                cluster_corpus(source, root / "out.jsonl", root / "report.json", clusters=1)

    def test_rejects_nonfinite_features(self):
        rows = [row("a", "train", "artist-a", [float("nan")] + [0.0] * 18, None)]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.jsonl"
            source.write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "finite numbers"):
                cluster_corpus(source, root / "out.jsonl", root / "report.json", clusters=1)


if __name__ == "__main__":
    unittest.main()
