import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.train_baseline import train


def sample(record_id, group_id, split, label, level):
    return {
        "record_id": record_id,
        "track_group_id": group_id,
        "split": split,
        "feature_schema_version": 1,
        "features": [level] * 19,
        "labels": {"bass_character": label},
        "provenance": {
            "source": "synthetic-unit-test",
            "license": "CC0-1.0",
            "attribution": "generated fixture",
            "labeler": "unit-test",
            "label_confidence": 1.0,
        },
    }


class BaselineTrainerTests(unittest.TestCase):
    def make_dataset(self, directory, omit_test_class=False):
        path = Path(directory) / "synthetic.jsonl"
        rows = []
        for split, count in (("train", 8), ("validation", 3), ("test", 3)):
            for label, level in (("deep_sub_dominant", 0.1),
                                 ("transient_weighted", 0.9)):
                if omit_test_class and split == "test" and label == "transient_weighted":
                    continue
                for i in range(count):
                    rows.append(sample(
                        f"{split}-{label}-{i}",
                        f"{split}-{label}-track-{i}",
                        split, label, level,
                    ))
        path.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                        encoding="utf-8")
        return path

    def test_trains_reproducible_baseline_and_reports_held_out_metrics(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = self.make_dataset(directory)
            output_a = Path(directory) / "model-a.json"
            output_b = Path(directory) / "model-b.json"
            first = train(dataset, output_a, epochs=150, learning_rate=0.5,
                          min_train_per_class=4)
            second = train(dataset, output_b, epochs=150, learning_rate=0.5,
                           min_train_per_class=4)
            self.assertEqual(first["weights"], second["weights"])
            self.assertEqual(first["biases"], second["biases"])
            self.assertEqual(first["held_out_test_metrics"]["accuracy"], 1.0)
            self.assertEqual(first["held_out_test_metrics"]["macro_f1"], 1.0)
            self.assertEqual(json.loads(output_a.read_text())["task"], "bass_character")

    def test_refuses_schema_v2_until_model_runtime_is_migrated(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = self.make_dataset(directory)
            rows = [json.loads(line) for line in dataset.read_text().splitlines()]
            for row in rows:
                row["feature_schema_version"] = 2
                row["features"] = [0.5] * 23
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
            with self.assertRaisesRegex(ValueError, "supports feature schema v1 only"):
                train(dataset, Path(directory) / "model.json", epochs=10,
                      min_train_per_class=4)

    def test_rejects_class_missing_from_held_out_test(self):
        with tempfile.TemporaryDirectory() as directory:
            dataset = self.make_dataset(directory, omit_test_class=True)
            with self.assertRaisesRegex(ValueError, "test split missing classes"):
                train(dataset, Path(directory) / "model.json", epochs=10,
                      min_train_per_class=4)


if __name__ == "__main__":
    unittest.main()
