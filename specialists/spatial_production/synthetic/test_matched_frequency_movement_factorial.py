import tempfile
import unittest

try:
    from .matched_frequency_movement_factorial import run_factorial
except ImportError:
    from matched_frequency_movement_factorial import run_factorial


class MatchedFrequencyMovementFactorialTests(unittest.TestCase):
    def test_factorial_is_paired_and_reports_all_nuisance_axes(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_factorial(tmp, pairs_per_cell=2)
        self.assertEqual(report['factorial_cells'], 144)
        self.assertEqual(report['paired_scene_count'], 288)
        self.assertEqual(report['rendered_scene_count'], 576)
        self.assertFalse(report['estimator_fitted'])
        self.assertFalse(report['thresholds_calibrated'])
        self.assertFalse(report['human_gold_present'])
        self.assertEqual(report['factors']['source_1_frequency_offset_hz'], [0.0, 30.0, 180.0, 600.0])
        self.assertEqual(set(report['paired_delta_moving_minus_static']), {'low', 'low_mid', 'high_mid', 'high'})
        self.assertEqual(set(report['factor_stratified_paired_deltas']), {'recipe', 'frequency_offset_hz', 'moving_source_level_db', 'movement_cycles', 'stereo_width'})
        for band in report['paired_delta_moving_minus_static'].values():
            for metric in band.values():
                self.assertEqual(metric['count'], 288)


if __name__ == '__main__':
    unittest.main()
