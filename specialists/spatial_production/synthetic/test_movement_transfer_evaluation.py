import json
import tempfile
import unittest
from pathlib import Path

from .feature_extraction import FEATURE_SCHEMA_VERSION
from .test_movement_calibration import make_row
from .movement_transfer_evaluation import evaluate_frozen_calibration


class MovementTransferEvaluationTests(unittest.TestCase):
    def test_uses_frozen_parameters_on_external_splits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            calibration = {
                "experiment": "spatial_movement_univariate_calibration",
                "feature_schema_version": FEATURE_SCHEMA_VERSION,
                "selected_feature": "pan_position_p90_p10_range",
                "selected_parameters": {"slope": 2.0, "intercept": 0.1},
            }
            calibration_path = root / "calibration.json"
            calibration_path.write_text(json.dumps(calibration))
            rows = []
            for split, offset in (("train", 0), ("validation", 10),
                                  ("test", 20)):
                for index in range(3):
                    row = make_row(index + offset, split)
                    # Deliberately shift the external feature/target relation.
                    row["features"]["pan_position_p90_p10_range"] = 0.05 + index * 0.01
                    row["targets"]["movement_extent_setting"]["value"] = (
                        0.04 + index * 0.01
                    )
                    rows.append(row)
            features_path = root / "external.jsonl"
            features_path.write_text("".join(
                json.dumps(row) + "\n" for row in rows
            ))
            output_path = root / "transfer.json"
            result = evaluate_frozen_calibration(
                calibration_path, features_path, output_path
            )
            self.assertEqual(result["selected_feature"],
                             "pan_position_p90_p10_range")
            self.assertEqual(result["frozen_parameters"],
                             {"slope": 2.0, "intercept": 0.1})
            self.assertEqual(result["split_counts"],
                             {"train": 3, "validation": 3, "test": 3})
            self.assertAlmostEqual(
                result["split_metrics"]["test"]["mae"], 0.17, places=8
            )
            self.assertFalse(result["human_gold_present"])
            self.assertEqual(json.loads(output_path.read_text()), result)

    def test_rejects_wrong_calibration_experiment(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            calibration_path = root / "calibration.json"
            calibration_path.write_text(json.dumps({"experiment": "other"}))
            features_path = root / "features.jsonl"
            features_path.write_text("")
            with self.assertRaises(ValueError):
                evaluate_frozen_calibration(
                    calibration_path, features_path, root / "out.json"
                )


if __name__ == "__main__":
    unittest.main()
