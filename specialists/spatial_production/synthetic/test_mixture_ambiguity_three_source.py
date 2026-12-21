import tempfile
import unittest

try:
    from .mixture_ambiguity_three_source import (
        ALL_TRAIN_PAIRS, run_audit,
    )
except ImportError:
    from mixture_ambiguity_three_source import (
        ALL_TRAIN_PAIRS, run_audit,
    )


class MixtureAmbiguityThreeSourceTests(unittest.TestCase):
    def test_two_source_training_is_evaluated_on_three_source_mixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, train_scenarios=4,
                               validation_scenarios=4, test_scenarios=4)
        self.assertEqual(report["training"]["source_counts_seen_in_training"], [1, 2])
        self.assertFalse(report["heldout_tests"]["source_count_three_seen_in_training"])
        self.assertEqual(report["heldout_tests"]["source_count_seen_in_test"], [1, 3])
        self.assertTrue(report["training"]["audio_features_only"])
        self.assertTrue(report["training"]["source_count_and_renderer_metadata_excluded_from_features"])
        self.assertFalse(report["heldout_tests"]["test_data_used_for_threshold_or_model_selection"])
        self.assertFalse(report["interpretation"]["threshold_is_production_calibrated"])
        self.assertFalse(report["interpretation"]["automatic_abstention_enabled"])
        self.assertTrue(report["interpretation"]["selective_risk_is_report_only"])
        self.assertEqual(set(tuple(pair) for pair in report["training"]["all_ordered_two_source_pairs_trained"]),
                         set(ALL_TRAIN_PAIRS))
        self.assertEqual(set(report["reports"]), {
            "validation", "heldout_three_source_generalization",
            "heldout_three_source_acoustic_corner",
            "heldout_three_source_relative_levels",
        })
        for name in ("heldout_three_source_generalization",
                     "heldout_three_source_acoustic_corner",
                     "heldout_three_source_relative_levels"):
            metrics = report["reports"][name]["classification"]
            self.assertEqual(metrics["n"], 8)
            self.assertEqual(metrics["true_positive"] + metrics["false_negative"], 4)
            self.assertEqual(metrics["false_positive"] + metrics["true_negative"], 4)
            self.assertEqual([row["coverage"] for row in
                              report["reports"][name]["selective_risk_curve"]],
                             [0.25, 0.5, 0.75, 1.0])

    def test_rejects_too_small_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, train_scenarios=3,
                          validation_scenarios=4, test_scenarios=4)


if __name__ == "__main__":
    unittest.main()
