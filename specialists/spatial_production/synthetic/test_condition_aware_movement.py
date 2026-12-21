import json
import math
import random
import tempfile
import unittest
from pathlib import Path

try:
    from .condition_aware_movement import (
        CONDITION_FEATURES, PAN_FEATURES, run_condition_aware_movement,
    )
    from .feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION
except ImportError:
    from condition_aware_movement import (
        CONDITION_FEATURES, PAN_FEATURES, run_condition_aware_movement,
    )
    from feature_extraction import FEATURE_NAMES, FEATURE_SCHEMA_VERSION


class ConditionAwareMovementTests(unittest.TestCase):
    def _rows(self):
        rng = random.Random(81)
        rows = []
        for split, count, movement_range in (
            ("train", 80, (0.0, 0.12)),
            ("validation", 30, (0.12, 0.17)),
            ("test", 30, (0.17, 0.22)),
        ):
            for index in range(count):
                movement = rng.uniform(*movement_range)
                context = rng.uniform(-1.0, 1.0)
                features = {name: rng.uniform(-0.5, 0.5) for name in FEATURE_NAMES}
                features["pan_position_p90_p10_range"] = movement * (1.0 + 0.8 * context)
                features["pan_position_std"] = features["pan_position_p90_p10_range"] * 0.4
                features["pan_total_variation"] = features["pan_position_p90_p10_range"] * 2.0
                features["mid_side_energy_ratio_db"] = context
                features["interchannel_correlation"] = -context
                target = movement
                rows.append({
                    "scene_id": f"{split}-{index}",
                    "split": split,
                    "feature_schema_version": FEATURE_SCHEMA_VERSION,
                    "features": features,
                    "targets": {"movement_extent_setting": {"value": target}},
                    "strata": {"source_kind": "audit-only", "stereo_width_band": "audit-only"},
                })
        return rows

    def test_condition_aware_model_uses_only_audio_features_and_reports_test_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "features.jsonl"
            output = Path(tmp) / "metrics.json"
            rows = self._rows()
            source.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            report = run_condition_aware_movement(source, output)
            self.assertTrue(output.exists())
            self.assertFalse(report["condition_metadata_used_as_features"])
            self.assertFalse(report["generator_settings_used_as_features"])
            self.assertEqual(report["split_counts"], {"train": 80, "validation": 30, "test": 30})
            aware = report["models"]["condition_aware_interaction_ridge"]
            global_model = report["models"]["global_audio_feature_ridge"]
            self.assertIn(aware["selected_ridge_lambda"], (0.01, 0.1, 1.0, 10.0, 100.0))
            self.assertEqual(aware["feature_count"], len(FEATURE_NAMES) + len(PAN_FEATURES) * len(CONDITION_FEATURES))
            self.assertEqual(aware["test_metrics"]["n"], 30)
            self.assertEqual(global_model["test_metrics"]["n"], 30)
            self.assertIn("source_kind", aware["test_group_metrics"])
            saved = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(saved["experiment"], "spatial_condition_aware_movement_interactions")

    def test_audit_strata_do_not_change_model_predictions(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_a = Path(tmp) / "a.jsonl"
            source_b = Path(tmp) / "b.jsonl"
            rows_a = self._rows()
            rows_b = json.loads(json.dumps(rows_a))
            for row in rows_b:
                row["strata"] = {"source_kind": "different-audit-label",
                                 "stereo_width_band": "different-audit-label"}
            source_a.write_text("".join(json.dumps(row) + "\n" for row in rows_a), encoding="utf-8")
            source_b.write_text("".join(json.dumps(row) + "\n" for row in rows_b), encoding="utf-8")
            report_a = run_condition_aware_movement(source_a, Path(tmp) / "a.json")
            report_b = run_condition_aware_movement(source_b, Path(tmp) / "b.json")
            for model in ("global_audio_feature_ridge", "condition_aware_interaction_ridge"):
                self.assertEqual(report_a["models"][model]["validation_metrics"],
                                 report_b["models"][model]["validation_metrics"])
                self.assertEqual(report_a["models"][model]["test_metrics"],
                                 report_b["models"][model]["test_metrics"])


if __name__ == "__main__":
    unittest.main()
