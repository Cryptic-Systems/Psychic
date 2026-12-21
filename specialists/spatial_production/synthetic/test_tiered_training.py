import json
import tempfile
import unittest
from pathlib import Path

from .feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION
from .baseline_training import TARGET_NAMES
from .tiered_training import build_tiered_rows, run_tiered_baseline, silver_proxy_targets


def make_row(index, split):
    features = {name: float(index) / 10.0 for name in FEATURE_NAMES}
    features["ild_mean_db"] = float(index - 5)
    features["pan_position_p90_p10_range"] = float(index) / 10.0
    features["mid_side_energy_ratio_db"] = float(index - 10)
    return {
        "scene_id": f"scene-{index}",
        "split": split,
        "feature_schema_version": FEATURE_SCHEMA_VERSION,
        "features": features,
        "strata": {
            "source_kind": ("harmonic", "percussive", "noise")[index % 3],
            "stereo_width_band": ("narrow", "medium", "wide")[index % 3],
            "movement_cycles_band": ("slow", "fast")[index % 2],
            "source_level_band": ("quiet", "medium", "loud")[index % 3],
        },
        "targets": {
            name: {"value": float(index) / 10.0}
            for name in TARGET_NAMES
        },
    }


class SpatialTieredTrainingTests(unittest.TestCase):
    def write_features(self, path):
        rows = [make_row(i, "train") for i in range(8)]
        rows += [make_row(i + 8, "validation") for i in range(4)]
        rows += [make_row(i + 12, "test") for i in range(4)]
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def test_silver_proxy_is_explicit_and_bounded(self):
        proxy = silver_proxy_targets(make_row(5, "train")["features"])
        self.assertEqual(set(proxy), set(TARGET_NAMES))
        self.assertTrue(all(0.0 <= value <= 1.0 for value in proxy.values()))

    def test_only_training_rows_receive_silver_and_gold_is_construction_truth(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "features.jsonl"
            self.write_features(source)
            rows = build_tiered_rows(source)
            self.assertEqual(len(rows), 16)
            self.assertTrue(all(row["gold_targets"]["base_pan_setting"]["origin"]
                                == "synthetic_construction" for row in rows))
            self.assertTrue(all(bool(row["silver_targets"]) for row in rows
                                if row["split"] == "train"))
            self.assertTrue(all(not row["silver_targets"] for row in rows
                                if row["split"] != "train"))

    def test_tiered_model_evaluates_against_gold_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "features.jsonl"
            self.write_features(source)
            result = run_tiered_baseline(source, root / "metrics.json")
            self.assertFalse(result["human_gold_present"])
            self.assertEqual(result["silver_training_examples"], 8)
            self.assertEqual(result["split_counts"],
                             {"train": 8, "validation": 4, "test": 4})
            for target in TARGET_NAMES:
                for split in ("validation", "test"):
                    report = result["metrics_by_target"][target][split]
                    self.assertEqual(report["evaluation_tier"], "gold_only")
                    self.assertEqual(report["metrics"]["n"], 4)
                    self.assertIn("pan_total_variation", report["diagnostics"]["feature_target_pearson_r"])
                    groups = report["diagnostics"]["nuisance_group_metrics"]
                    self.assertIn("source_kind", groups)
                    self.assertNotEqual(set(groups["source_kind"]), {"unknown"})
                    for field in ("source_kind", "stereo_width_band",
                                  "movement_cycles_band", "source_level_band"):
                        self.assertEqual(sum(item["n"] for item in groups[field].values()), 4)
            saved = json.loads((root / "metrics.json").read_text())
            self.assertEqual(saved, result)

    def test_rejects_bad_feature_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "features.jsonl"
            row = make_row(0, "train")
            row["feature_schema_version"] = "old"
            source.write_text(json.dumps(row) + "\n")
            with self.assertRaises(ValueError):
                build_tiered_rows(source)


if __name__ == "__main__":
    unittest.main()
