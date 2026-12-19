import tempfile
import unittest
from pathlib import Path

try:
    from .benchmark import build_manifest, scenarios, split_for_seed, recipe_split_for_case
except ImportError:
    from benchmark import build_manifest, scenarios, split_for_seed, recipe_split_for_case


class BenchmarkCatalogTests(unittest.TestCase):
    def test_catalog_has_controls_treatments_and_counterexamples(self):
        rows = scenarios()
        self.assertGreaterEqual(len(rows), 30)
        self.assertTrue({"control", "treatment", "counterexample"}.issubset(
            {row["role"] for row in rows}))

    def test_seed_splits_are_disjoint_and_explicit(self):
        self.assertEqual(split_for_seed(101), "train")
        self.assertEqual(split_for_seed(202), "validation")
        self.assertEqual(split_for_seed(303), "test")
        self.assertEqual(split_for_seed(404), "unassigned")

    def test_recipe_family_holdout_is_explicit(self):
        self.assertEqual(recipe_split_for_case("recipe_family_train_harmonic"), "train")
        self.assertEqual(recipe_split_for_case("recipe_family_validation_percussive"), "validation")
        self.assertEqual(recipe_split_for_case("recipe_family_test_noise"), "test")
        self.assertEqual(recipe_split_for_case("source_mixed_recipes"), "not_in_recipe_holdout")

    def test_manifest_only_writes_metadata_not_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = build_manifest(tmp, render=False)
            root = Path(tmp)
            self.assertEqual(len(records), len(scenarios()) * 3)
            self.assertTrue((root / "manifest.jsonl").exists())
            self.assertEqual(list(root.glob("*.wav")), [])
            self.assertEqual({r["seed_split"] for r in records},
                             {"train", "validation", "test"})
            self.assertEqual({r["recipe_split"] for r in records},
                             {"train", "validation", "test", "not_in_recipe_holdout"})

    def test_paired_width_case_changes_only_width(self):
        rows = {row["case_id"]: row["config"] for row in scenarios()}
        control, treatment = rows["width_mono_control"], rows["width_wide_treatment"]
        self.assertEqual(control.seed, treatment.seed)
        self.assertEqual(control.source_count, treatment.source_count)
        self.assertEqual(control.placement_pan, treatment.placement_pan)
        self.assertNotEqual(control.stereo_width, treatment.stereo_width)

    def test_rendered_separation_cases_export_source_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = build_manifest(tmp, seeds=(101,), render=True)
            target = next(r for r in records if r["case_id"] == "spectral_overlap_identical")
            refs_dir = Path(tmp) / target["source_references_dir"]
            self.assertEqual(target["source_reference_count"], 2)
            self.assertTrue((refs_dir / "references.json").exists())
            self.assertEqual(len(list(refs_dir.glob("source_*.wav"))), 2)

    def test_frequency_dependent_pan_cases_export_source_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            records = build_manifest(tmp, seeds=(101,), render=True)
            target = next(r for r in records if r["case_id"] == "frequency_pan_split_bands")
            refs_dir = Path(tmp) / target["source_references_dir"]
            self.assertEqual(target["source_reference_count"], 2)
            self.assertTrue((refs_dir / "references.json").exists())

    def test_movement_confounds_include_fixed_pan_content_change_and_pan_motion(self):
        rows = {row["case_id"]: row for row in scenarios()}
        fixed = rows["movement_content_change_fixed_pan"]["config"]
        moving = rows["movement_constant_content_pan"]["config"]
        self.assertEqual(fixed.source_movement_extents, (0.0, 0.0))
        self.assertNotEqual(fixed.source_kinds, moving.source_kinds)
        self.assertEqual(moving.source_movement_extents, (0.0, 0.7))

    def test_overlap_cases_cover_separated_and_identical_frequencies(self):
        rows = {row["case_id"]: row["config"] for row in scenarios()}
        self.assertEqual(rows["spectral_overlap_identical"].source_frequency_offsets_hz,
                         (0.0, 0.0))
        self.assertEqual(rows["spectral_overlap_near"].source_frequency_offsets_hz,
                         (-4.0, 4.0))


if __name__ == "__main__":
    unittest.main()
