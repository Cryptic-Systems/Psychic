import tempfile, unittest
try:
    from .matched_false_movement_confounds import CONDITIONS, run_audit
except ImportError:
    from matched_false_movement_confounds import CONDITIONS, run_audit
class MatchedFalseMovementTests(unittest.TestCase):
    def test_paired_conditions(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=run_audit(tmp,pairs_per_cell=2)
        self.assertEqual(r["factorial_cells"],18)
        self.assertEqual(r["paired_scene_count"],36)
        self.assertEqual(r["rendered_scene_count"],36*len(CONDITIONS))
        self.assertFalse(r["estimator_fitted"])
        self.assertFalse(r["thresholds_calibrated"])
        self.assertFalse(r["human_gold_present"])
        for c in CONDITIONS:
            for b in r["paired_delta_vs_static"][c].values():
                for m in b.values(): self.assertEqual(m["count"],36)
if __name__=="__main__": unittest.main()
