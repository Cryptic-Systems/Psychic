import tempfile
import unittest

try:
    from .mixture_ambiguity_domain_randomization import (
        HELDOUT_PAIRS, TRAIN_PAIRS, run_audit,
    )
except ImportError:
    from mixture_ambiguity_domain_randomization import (
        HELDOUT_PAIRS, TRAIN_PAIRS, run_audit,
    )


class MixtureAmbiguityDomainRandomizationTests(unittest.TestCase):
    def test_domain_randomized_challenger_keeps_test_and_metadata_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, train_scenarios=4,
                               validation_scenarios=4, test_scenarios=4)
        self.assertTrue(report["training"]["audio_features_only"])
        self.assertTrue(report["training"]["source_count_and_renderer_metadata_excluded_from_features"])
        self.assertFalse(report["heldout_tests"]["test_data_used_for_threshold_or_model_selection"])
        self.assertFalse(report["interpretation"]["threshold_is_production_calibrated"])
        self.assertFalse(report["interpretation"]["automatic_abstention_enabled"])
        self.assertTrue(report["interpretation"]["selective_risk_is_report_only"])
        self.assertEqual(set(report["training"]["source_kinds"]),
                         {"harmonic", "noise", "percussive"})
        self.assertEqual(set(tuple(pair) for pair in report["training"]["trained_source_pairs"]),
                         set(TRAIN_PAIRS))
        self.assertTrue(set(HELDOUT_PAIRS).isdisjoint(
            set(tuple(pair) for pair in report["training"]["trained_source_pairs"])))
        self.assertEqual(set(report["reports"]), {
            "validation", "heldout_source_pair_composition",
            "heldout_joint_acoustic_corner", "heldout_relative_level_extremes",
        })
        for name in ("heldout_source_pair_composition",
                     "heldout_joint_acoustic_corner",
                     "heldout_relative_level_extremes"):
            metrics = report["reports"][name]["classification"]
            self.assertEqual(metrics["n"], 8)
            self.assertEqual(metrics["true_positive"] + metrics["false_negative"], 4)
            self.assertEqual(metrics["false_positive"] + metrics["true_negative"], 4)
            curve = report["reports"][name]["selective_risk_curve"]
            self.assertEqual([row["coverage"] for row in curve],
                             [0.25, 0.5, 0.75, 1.0])

    def test_rejects_too_small_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, train_scenarios=3,
                          validation_scenarios=4, test_scenarios=4)


if __name__ == "__main__":
    unittest.main()
