import tempfile
import unittest

try:
    from .mixture_ambiguity_four_source import run_audit, _make_four_source_test
except ImportError:
    from mixture_ambiguity_four_source import run_audit, _make_four_source_test


class MixtureAmbiguityFourSourceTests(unittest.TestCase):
    def test_one_to_three_source_training_is_evaluated_on_four_source_mixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, train_scenarios=4,
                               validation_scenarios=4, test_scenarios=4)
        self.assertEqual(report["training"]["source_counts_seen_in_training"], [1, 2, 3])
        self.assertFalse(report["heldout_tests"]["source_count_four_seen_in_training"])
        self.assertEqual(report["heldout_tests"]["source_counts_seen_in_test"], [1, 4])
        self.assertTrue(report["training"]["audio_features_only"])
        self.assertTrue(report["training"]["source_count_and_renderer_metadata_excluded_from_features"])
        self.assertTrue(report["training"]["single_source_control_matches_primary_source_gain"])
        self.assertEqual(report["training"]["training_relative_gain_offsets_db"], [-24.0, 24.0])
        self.assertFalse(report["heldout_tests"]["test_data_used_for_threshold_or_model_selection"])
        self.assertFalse(report["interpretation"]["threshold_is_production_calibrated"])
        self.assertFalse(report["interpretation"]["automatic_abstention_enabled"])
        self.assertTrue(report["interpretation"]["selective_risk_is_report_only"])
        self.assertEqual(set(report["reports"]), {
            "validation", "heldout_four_source_generalization",
            "heldout_four_source_acoustic_corner",
            "heldout_four_source_relative_levels",
        })
        for name in ("heldout_four_source_generalization",
                     "heldout_four_source_acoustic_corner",
                     "heldout_four_source_relative_levels"):
            metrics = report["reports"][name]["classification"]
            self.assertEqual(metrics["n"], 8)
            self.assertEqual(metrics["true_positive"] + metrics["false_negative"], 4)
            self.assertEqual(metrics["false_positive"] + metrics["true_negative"], 4)
            self.assertEqual([row["coverage"] for row in
                              report["reports"][name]["selective_risk_curve"]],
                             [0.25, 0.5, 0.75, 1.0])


    def test_extreme_gain_test_respects_renderer_bounds(self):
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            rows = _make_four_source_test(Path(tmp), "levels", 4, 0)
        mixture_rows = [row for row in rows if row["label"] == 1]
        offsets = [value for row in mixture_rows
                   for value in row["secondary_level_offsets_db"]]
        self.assertLessEqual(max(offsets), 24.0)
        self.assertGreaterEqual(min(offsets), -60.0)
        self.assertLessEqual(min(offsets), -48.0)

    def test_rejects_too_small_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, train_scenarios=3,
                          validation_scenarios=4, test_scenarios=4)


if __name__ == "__main__":
    unittest.main()
