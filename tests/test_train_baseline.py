import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.train_baseline import metrics, train


def row(record_id, split, label, feature):
    return {
        "record_id": record_id,
        "track_group_id": record_id,
        "split": split,
        "feature_schema_version": 1,
        "features": [feature] + [0.0] * 18,
        "labels": {"bass_character": label},
        "provenance": {
            "source": "unit-test",
            "license": "CC0-1.0",
            "attribution": "synthetic test fixture",
            "labeler": "test",
            "label_confidence": 1.0,
        },
    }


class BalancedTrainingTests(unittest.TestCase):
    def test_training_uses_normalized_inverse_frequency_weights(self):
        rows = []
        for i in range(4):
            rows.append(row(f"d{i}", "train", "deep_sub_dominant", 0.8))
        for i in range(2):
            rows.append(row(f"t{i}", "train", "transient_weighted", -0.8))
        for split in ("validation", "test"):
            rows.append(row(f"{split}-d", split, "deep_sub_dominant", 0.8))
            rows.append(row(f"{split}-t", split, "transient_weighted", -0.8))

        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "features.jsonl"
            output = Path(directory) / "model.json"
            dataset.write_text(
                "\n".join(json.dumps(item) for item in rows) + "\n",
                encoding="utf-8",
            )
            artifact = train(dataset, output, epochs=20, min_train_per_class=1)

            weights = artifact["training"]["class_weights"]
            self.assertAlmostEqual(weights["deep_sub_dominant"], 0.75)
            self.assertAlmostEqual(weights["transient_weighted"], 1.5)
            self.assertEqual(
                artifact["training"]["imbalance_strategy"],
                "inverse_frequency_normalized_per_example_weighting",
            )
            self.assertEqual(artifact["held_out_test_metrics"]["examples"], 2)
            self.assertIn("balanced_accuracy", artifact["held_out_test_metrics"])
            self.assertTrue(output.exists())

    def test_balanced_accuracy_is_macro_average_of_recall(self):
        labels = ["deep_sub_dominant", "transient_weighted"]
        rows = [
            row("a", "test", labels[0], 0.0),
            row("b", "test", labels[0], 0.0),
            row("c", "test", labels[1], 0.0),
            row("d", "test", labels[1], 0.0),
        ]
        # Zero logits tie to the first class: recalls are 1.0 and 0.0.
        result = metrics(rows, labels, [[0.0] * 19, [0.0] * 19], [0.0, 0.0])
        self.assertAlmostEqual(result["balanced_accuracy"], 0.5)


if __name__ == "__main__":
    unittest.main()
