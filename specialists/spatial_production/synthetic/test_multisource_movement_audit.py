import tempfile
import unittest

try:
    from .multisource_movement_audit import run_audit
except ImportError:
    from multisource_movement_audit import run_audit


class MultiSourceMovementAuditTests(unittest.TestCase):
    def test_frozen_single_source_estimator_is_only_diagnostic_on_mixtures(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_audit(tmp, seeds=2, train_count=16,
                               validation_count=4, test_count=4)
        self.assertFalse(report["evaluation"]["mixture_scenes_used_for_fitting_or_model_selection"])
        self.assertFalse(report["evaluation"]["source_count_metadata_used_as_feature"])
        self.assertEqual(report["evaluation"]["mixture_scenes_per_case"], 2)
        self.assertEqual(len(report["groups"]), 4)
        one_mover = report["groups"]["separated_one_mover"]
        self.assertFalse(one_mover["scalar_movement_target_is_semantically_unambiguous"])
        self.assertIsNone(one_mover["construction_setting_comparison"])
        self.assertIsNotNone(
            report["groups"]["separated_static"]["construction_setting_comparison"]
        )
        for group in report["groups"].values():
            self.assertTrue(group["prediction_min"] <= group["mean_frozen_prediction"])
            self.assertTrue(group["mean_frozen_prediction"] <= group["prediction_max"])

    def test_rejects_invalid_seed_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_audit(tmp, seeds=1, train_count=4,
                          validation_count=2, test_count=2)


if __name__ == "__main__":
    unittest.main()
