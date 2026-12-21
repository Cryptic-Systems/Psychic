import tempfile
import unittest

try:
    from .mixture_ambiguity import run_probe
except ImportError:
    from mixture_ambiguity import run_probe


class MixtureAmbiguityTests(unittest.TestCase):
    def test_probe_reports_controlled_multisource_counterfactuals(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_probe(tmp, seeds=2)
            self.assertEqual(report["record_count"], 10)
            self.assertFalse(report["estimator_fitted"])
            self.assertFalse(report["quality_thresholds_calibrated"])
            self.assertIn("separated_static", report["groups"])
            static = report["groups"]["separated_static"]
            self.assertEqual(static["construction"]["source_movement_extents"], [0.0, 0.0])
            self.assertEqual(static["construction"]["source_count"], 2)
            self.assertEqual(static["scene_count"], 2)
            for metric in static["metrics"].values():
                self.assertTrue(metric["min"] <= metric["mean"] <= metric["max"])

    def test_rejects_invalid_seed_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                run_probe(tmp, seeds=1)


if __name__ == "__main__":
    unittest.main()
