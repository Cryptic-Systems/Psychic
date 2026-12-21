import json
import tempfile
import unittest
from pathlib import Path

from .feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION
from .baseline_training import TARGET_NAMES
from .movement_calibration import (
    CANDIDATE_FEATURES, run_movement_calibration,
)


def make_row(index, split):
    target = (0.01 * index) if split == "train" else (
        0.12 + 0.0005 * index if split == "validation" else 0.17 + 0.0005 * index
    )
    features = {name: 0.0 for name in FEATURE_NAMES}
    # Exact monotonic proxy for the chosen target; distractors are weaker.
    features["pan_position_p90_p10_range"] = target * 2.0 + 0.03
    features["pan_position_std"] = target * 3.0 + 0.1
    features["pan_total_variation"] = target * 1.5 + (index % 3) * 0.02
    return {
        "scene_id": f"{split}-{index}",
        "split": split,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": features,
        "targets": {
            name: {"value": target if name == "movement_extent_setting" else 0.0}
            for name in TARGET_NAMES
        },
    }


class MovementCalibrationTests(unittest.TestCase):
    def test_selects_on_validation_and_reports_untouched_test(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = [make_row(i, "train") for i in range(8)]
            rows += [make_row(i + 8, "validation") for i in range(4)]
            rows += [make_row(i + 12, "test") for i in range(4)]
            source = root / "features.jsonl"
            source.write_text("".join(json.dumps(row) + "\n" for row in rows))
            result = run_movement_calibration(\n                source, root / "metrics.json", "mixed_condition_movement_holdout"\n            )
            self.assertEqual(result["candidate_features"], list(CANDIDATE_FEATURES))
            expected = min(
                result["candidate_validation_metrics"],
                key=lambda item: item["validation_metrics"]["mae"],
            )
            self.assertEqual(result["selected_feature"], expected["feature"])
            self.assertEqual(result["selected_candidate"]["validation"],
                             expected["validation_metrics"])
            self.assertEqual(result["selected_candidate"]["test"]["n"], 4)
            self.assertLess(result["selected_candidate"]["test"]["mae"], 1e-10)
            self.assertEqual(result["tiered_ridge_comparator"]["test"]["n"], 4)
            self.assertFalse(result["human_gold_present"])\n            self.assertEqual(result["dataset_condition"],\n                             "mixed_condition_movement_holdout")
            self.assertEqual(json.loads((root / "metrics.json").read_text()), result)

    def test_rejects_insufficient_partition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = [make_row(0, "train"), make_row(1, "validation")]
            source = root / "features.jsonl"
            source.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaises(ValueError):
                run_movement_calibration(source, root / "metrics.json")


if __name__ == "__main__":
    unittest.main()
