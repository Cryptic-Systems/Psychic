import json
import tempfile
import unittest
from pathlib import Path

try:
    from .parameter_sweep import build_parameter_sweep
    from .feature_extraction import extract_feature_dataset
    from .baseline_training import run_baseline, TARGET_NAMES
except ImportError:
    from parameter_sweep import build_parameter_sweep
    from feature_extraction import extract_feature_dataset
    from baseline_training import run_baseline, TARGET_NAMES


class BaselineTrainingTests(unittest.TestCase):
    def test_small_end_to_end_baseline_is_reproducible_and_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_parameter_sweep(
                root, {"train": 8, "validation": 4, "test": 4}, render=True)
            extract_feature_dataset(
                root / "manifest.jsonl", root, root / "features.jsonl")
            result = run_baseline(root / "features.jsonl", root / "metrics.json")
            self.assertEqual(result["target_names"], list(TARGET_NAMES))
            self.assertEqual(result["split_counts"],
                             {"train": 8, "validation": 4, "test": 4})
            self.assertEqual(set(result["metrics_by_target"]), set(TARGET_NAMES))
            for target in TARGET_NAMES:
                for split in ("validation", "test"):
                    metric = result["metrics_by_target"][target][split]["ridge"]
                    self.assertEqual(metric["n"], 4)
                    self.assertTrue(metric["mae"] >= 0)
                    self.assertTrue(metric["rmse"] >= 0)
                    report = result["metrics_by_target"][target][split]
                    self.assertEqual(report["target_distribution"]["n"], 4)
                    self.assertEqual(set(report["feature_target_pearson_r"]),
                                     set(result["feature_names"]))
                    self.assertEqual(set(report["stratified_metrics"]), {
                        "source_kind", "stereo_width_band", "movement_cycles_band", "source_level_band"
                    })
                    for groups in report["stratified_metrics"].values():
                        self.assertEqual(sum(group["n"] for group in groups.values()), 4)
                        for group in groups.values():
                            self.assertIn("ridge", group)
                            self.assertIn("train_mean_constant", group)
            saved = json.loads((root / "metrics.json").read_text())
            self.assertEqual(saved, result)
            self.assertIn("depth", result["not_evaluated"])

    def test_rejects_feature_schema_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.jsonl"
            rows = []
            for split in ("train", "train", "validation", "validation", "test", "test"):
                rows.append({
                    "feature_schema_version": "0.1.0",
                    "split": split,
                    "features": {name: 0.0 for name in (
                        "mid_side_energy_ratio_db", "interchannel_correlation",
                        "channel_balance_db_left_over_right", "ild_mean_db",
                        "ild_std_db", "ild_range_db", "ild_mean_absolute_step_db",
                        "ild_linear_slope_db_per_s")},
                    "targets": {name: {"value": 0.1} for name in TARGET_NAMES},
                })
            rows[0]["features"]["base_pan_setting"] = 0.1
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            with self.assertRaises(ValueError):
                run_baseline(path, Path(tmp) / "metrics.json")


if __name__ == "__main__":
    unittest.main()
