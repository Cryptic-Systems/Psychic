import tempfile
import unittest

try:
    from .mixture_ambiguity_detector import run_audit
except ImportError:
    from mixture_ambiguity_detector import run_audit


class MixtureAmbiguityDetectorTests(unittest.TestCase):
    def test_detector_uses_audio_only_and_keeps_threshold_research_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, train_scenarios=4,
                               validation_scenarios=4, test_scenarios=4)
        self.assertTrue(report["training"]["audio_features_only"])
        self.assertTrue(report["training"]["source_count_and_renderer_metadata_excluded_from_features"])
        self.assertFalse(report["heldout_tests"]["test_data_used_for_threshold_or_model_selection"])
        self.assertFalse(report["interpretation"]["threshold_is_production_calibrated"])
        self.assertFalse(report["interpretation"]["automatic_abstention_enabled"])
        self.assertFalse(report["interpretation"]["scores_are_probabilities"])
        self.assertEqual(set(report["reports"]), {
            "validation", "heldout_source_family", "heldout_overlap_width",
            "heldout_relative_levels"
        })
        for name in ("heldout_source_family", "heldout_overlap_width",
                     "heldout_relative_levels"):
            metrics = report["reports"][name]["classification"]
            self.assertEqual(metrics["n"], 8)
            self.assertEqual(metrics["true_positive"] + metrics["false_negative"], 4)
            self.assertEqual(metrics["false_positive"] + metrics["true_negative"], 4)
        level_groups = report["reports"]["heldout_relative_levels"]["by_secondary_level_offset_db"]
        self.assertEqual(set(level_groups), {"-24.0", "-18.0", "12.0", "18.0"})
        for metrics in level_groups.values():
            self.assertEqual(metrics["n"], 2)
            self.assertEqual(metrics["true_positive"] + metrics["false_negative"], 1)
            self.assertEqual(metrics["false_positive"] + metrics["true_negative"], 1)

    def test_rejects_too_small_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, train_scenarios=3,
                          validation_scenarios=4, test_scenarios=4)


if __name__ == "__main__":
    unittest.main()
