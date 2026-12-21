import json
import tempfile
import unittest
from pathlib import Path

try:
    from .parameter_sweep import build_parameter_sweep, MOVEMENT_ABLATIONS
except ImportError:
    from parameter_sweep import build_parameter_sweep, MOVEMENT_ABLATIONS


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
            self.assertEqual(audit["seed_offset"], 0)
            self.assertEqual(audit["split_seeds"], {
                "train": 17011, "validation": 27011, "test": 37011})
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
            self.assertEqual({row["experiment_condition"] for row in rows},
                             {"mixed_nuisance"})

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

    def test_movement_isolation_fixes_every_nontarget_setting(self):
        expected = {
            "sample_rate": 12000,
            "duration_s": 2.0,
            "source_count": 1,
            "placement_pan": 0.0,
            "movement_cycles": 1.0,
            "stereo_width": 0.0,
            "direct_to_reverb_db": 18.0,
            "reverb_decay_s": 0.0,
            "source_level_db": -6.0,
            "source_kind": "harmonic",
            "source_seed": 90210,
        }
        with tempfile.TemporaryDirectory() as tmp:
            rows, audit = build_parameter_sweep(
                tmp, {"train": 40, "validation": 20, "test": 20},
                render=False, movement_region_holdout=True,
                movement_isolation=True)
            self.assertTrue(audit["movement_isolation"])
            self.assertEqual(audit["fixed_nuisance_settings"], expected)
            self.assertEqual(audit["unique_render_seeds"], len(rows))
            self.assertEqual(audit["unique_configuration_signatures"], len(rows))
            self.assertEqual(len({row["config"]["seed"] for row in rows}), len(rows))
            self.assertEqual(len({row["configuration_signature_sha256"] for row in rows}), len(rows))
            for row in rows:
                config = row["config"]
                for key, value in expected.items():
                    if key == "source_kind":
                        self.assertEqual(config["source_kinds"], (value,))
                    else:
                        self.assertEqual(config[key], value)
                self.assertEqual(row["experiment_condition"],
                                 "movement_isolation_fixed_nuisance")
                self.assertEqual(row["nuisance_settings"]["fixed_nuisance_settings"],
                                 expected)
            values = {
                split: [row["config"]["movement_extent"] for row in rows
                        if row["split"] == split]
                for split in ("train", "validation", "test")
            }
            self.assertLessEqual(max(values["train"]), 0.12)
            self.assertGreaterEqual(min(values["validation"]), 0.12)
            self.assertLessEqual(max(values["validation"]), 0.17)
            self.assertGreaterEqual(min(values["test"]), 0.17)
            self.assertEqual(list(Path(tmp).glob("*.wav")), [])

    def test_each_movement_ablation_varies_only_its_named_nuisance(self):
        baseline = {
            "sample_rate": 12000, "duration_s": 2.0, "source_count": 1,
            "placement_pan": 0.0, "movement_cycles": 1.0, "stereo_width": 0.0,
            "direct_to_reverb_db": 18.0, "reverb_decay_s": 0.0,
            "source_level_db": -6.0, "source_seed": 90210,
        }
        for nuisance in MOVEMENT_ABLATIONS:
            with self.subTest(nuisance=nuisance), tempfile.TemporaryDirectory() as tmp:
                rows, audit = build_parameter_sweep(
                    tmp, {"train": 30, "validation": 12, "test": 12},
                    movement_region_holdout=True, movement_ablation=nuisance)
                self.assertEqual(audit["movement_ablation"], nuisance)
                self.assertEqual(audit["unique_configuration_signatures"], len(rows))
                self.assertEqual(audit["unique_render_seeds"], len(rows))
                self.assertEqual({row["ablation_variable"] for row in rows}, {nuisance})
                for row in rows:
                    config = row["config"]
                    for key, value in baseline.items():
                        if key != nuisance:
                            self.assertEqual(config[key], value)
                    if nuisance != "source_kind":
                        self.assertEqual(config["source_kinds"], ("harmonic",))
                    else:
                        self.assertIn(config["source_kinds"][0], ("harmonic", "percussive", "noise"))
                    self.assertEqual(row["experiment_condition"], f"movement_ablation_{nuisance}")
                movement = {
                    split: [row["config"]["movement_extent"] for row in rows if row["split"] == split]
                    for split in ("train", "validation", "test")
                }
                self.assertLessEqual(max(movement["train"]), 0.12)
                self.assertGreaterEqual(min(movement["validation"]), 0.12)
                self.assertLessEqual(max(movement["validation"]), 0.17)
                self.assertGreaterEqual(min(movement["test"]), 0.17)

    def test_seed_offset_creates_independent_reproducible_splits(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            rows_a, audit_a = build_parameter_sweep(
                first, {"train": 12, "validation": 5, "test": 5}, seed_offset=100000)
            rows_b, audit_b = build_parameter_sweep(
                second, {"train": 12, "validation": 5, "test": 5}, seed_offset=100000)
            rows_default, _ = build_parameter_sweep(
                str(Path(first) / "default"), {"train": 12, "validation": 5, "test": 5})
            signatures_a = {row["configuration_signature_sha256"] for row in rows_a}
            signatures_default = {row["configuration_signature_sha256"] for row in rows_default}
            self.assertEqual(rows_a, rows_b)
            self.assertEqual(audit_a, audit_b)
            self.assertEqual(audit_a["seed_offset"], 100000)
            self.assertTrue(signatures_a.isdisjoint(signatures_default))
            self.assertEqual(audit_a["cross_split_configuration_overlap"], 0)
            self.assertEqual(audit_a["cross_split_render_seed_overlap"], 0)
            self.assertEqual(audit_a["split_seeds"], {
                "train": 117011, "validation": 127011, "test": 137011})

    def test_rejects_negative_seed_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                build_parameter_sweep(tmp, seed_offset=-1)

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
