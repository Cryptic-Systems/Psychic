import json
import tempfile
import unittest
from pathlib import Path

try:
    from .parameter_sweep import build_parameter_sweep
except ImportError:
    from parameter_sweep import build_parameter_sweep


class ParameterSweepTests(unittest.TestCase):
    def test_metadata_only_sweep_has_disjoint_audited_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows, audit = build_parameter_sweep(
                tmp, {"train": 12, "validation": 5, "test": 5}, render=False)
            self.assertEqual(len(rows), 22)
            self.assertEqual(audit["unique_configuration_signatures"], 22)
            self.assertEqual(audit["unique_render_seeds"], 22)
            self.assertEqual(audit["cross_split_configuration_overlap"], 0)
            self.assertEqual(audit["cross_split_render_seed_overlap"], 0)
            self.assertEqual(list(Path(tmp).glob("*.wav")), [])
            saved = [json.loads(line) for line in
                     (Path(tmp) / "manifest.jsonl").read_text().splitlines()]
            self.assertEqual(len(saved), 22)
            self.assertEqual({row["split"] for row in saved},
                             {"train", "validation", "test"})
            self.assertEqual(set(saved[0]["targets"]), {
                "base_pan_setting", "movement_extent_setting",
                "stereo_width_transform_setting"})
            self.assertIn("movement_cycles", saved[0]["nuisance_settings"])
            self.assertIn("not perceived",
                          saved[0]["targets"]["base_pan_setting"]["semantics"])

    def test_movement_region_holdout_uses_disjoint_parameter_bands(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows, audit = build_parameter_sweep(
                tmp, {"train": 30, "validation": 12, "test": 12},
                render=False, movement_region_holdout=True)
            values = {
                split: [row["targets"]["movement_extent_setting"]["value"]
                        for row in rows if row["split"] == split]
                for split in ("train", "validation", "test")
            }
            self.assertLessEqual(max(values["train"]), 0.12)
            self.assertGreaterEqual(min(values["validation"]), 0.12)
            self.assertLessEqual(max(values["validation"]), 0.17)
            self.assertGreaterEqual(min(values["test"]), 0.17)
            self.assertTrue(audit["movement_region_holdout"])
            self.assertEqual(audit["cross_split_configuration_overlap"], 0)

    def test_parameter_sweep_is_reproducible(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            rows_a, audit_a = build_parameter_sweep(
                a, {"train": 4, "validation": 2, "test": 2})
            rows_b, audit_b = build_parameter_sweep(
                b, {"train": 4, "validation": 2, "test": 2})
            self.assertEqual(rows_a, rows_b)
            self.assertEqual(audit_a, audit_b)

    def test_rejects_missing_or_invalid_split_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_parameter_sweep(tmp, {"train": 2, "test": 1})
            with self.assertRaises(ValueError):
                build_parameter_sweep(tmp, {"train": 2, "validation": 0, "test": 1})


if __name__ == "__main__":
    unittest.main()
