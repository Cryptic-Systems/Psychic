import unittest

from .movement_evidence import summarize_movement_evidence


class MovementEvidenceTests(unittest.TestCase):
    def make_track(self, ild, rms=None, similarities=None):
        return {
            "ild_db_by_window": ild,
            "rms_by_window": rms if rms is not None else [0.2] * len(ild),
            "adjacent_spectral_similarity": (
                similarities if similarities is not None else [0.99] * max(0, len(ild) - 1)
            ),
        }

    def test_static_and_excursive_tracks_report_distinct_spatial_evidence(self):
        static = summarize_movement_evidence(
            self.make_track([0.0] * 12)
        )
        moving = summarize_movement_evidence(
            self.make_track([0.0, -1.0, -2.0, -3.0, -2.0, -1.0,
                             0.0, 1.0, 2.0, 3.0, 2.0, 1.0])
        )
        static_range = static["spatial_change_evidence"]["pan_position_p90_p10_range"]
        moving_range = moving["spatial_change_evidence"]["pan_position_p90_p10_range"]
        self.assertLess(static_range, 1e-9)
        self.assertGreater(moving_range, static_range + 0.05)

    def test_content_change_is_reported_separately_from_spatial_excursion(self):
        stable_content = summarize_movement_evidence(
            self.make_track([0.0, -1.0, -2.0, -1.0, 0.0],
                            similarities=[0.99] * 4)
        )
        changing_content = summarize_movement_evidence(
            self.make_track([0.0, -1.0, -2.0, -1.0, 0.0],
                            similarities=[0.2, 0.3, 0.2, 0.3])
        )
        self.assertEqual(
            stable_content["spatial_change_evidence"]["pan_position_p90_p10_range"],
            changing_content["spatial_change_evidence"]["pan_position_p90_p10_range"],
        )
        self.assertGreater(
            stable_content["content_change_evidence"]["mean_adjacent_spectral_similarity"],
            changing_content["content_change_evidence"]["mean_adjacent_spectral_similarity"],
        )

    def test_periodic_trajectory_has_reversals_and_repeated_shape_evidence(self):
        import math
        ild = [4.0 * math.sin(2.0 * math.pi * i / 16.0) for i in range(64)]
        result = summarize_movement_evidence(self.make_track(ild))
        shape = result["spatial_change_evidence"]["trajectory_shape"]
        self.assertGreater(shape["total_variation"], 0.1)
        self.assertGreaterEqual(shape["direction_reversals"], 4)
        self.assertIsNotNone(shape["strongest_autocorrelation"])
        self.assertGreater(shape["strongest_autocorrelation"], 0.5)
        self.assertIsNotNone(shape["strongest_autocorrelation_lag_windows"])
        self.assertEqual(result["diagnostic_state"], "abstain")
        self.assertIsNone(result["movement_label"])

    def test_static_trajectory_has_zero_path_length_and_no_periodicity(self):
        result = summarize_movement_evidence(self.make_track([0.0] * 16))
        shape = result["spatial_change_evidence"]["trajectory_shape"]
        self.assertEqual(shape["total_variation"], 0.0)
        self.assertEqual(shape["directional_consistency"], 0.0)
        self.assertIsNone(shape["strongest_autocorrelation"])
        self.assertIsNone(shape["strongest_autocorrelation_lag_windows"])

    def test_autocorrelation_search_has_a_fixed_lag_bound_for_long_tracks(self):
        import math
        ild = [3.0 * math.sin(2.0 * math.pi * i / 40.0) for i in range(2000)]
        result = summarize_movement_evidence(self.make_track(ild))
        shape = result["spatial_change_evidence"]["trajectory_shape"]
        self.assertEqual(shape["autocorrelation_search_limit_windows"], 256)
        self.assertLessEqual(shape["strongest_autocorrelation_lag_windows"], 256)

    def test_diagnostic_always_abstains_until_thresholds_are_validated(self):
        result = summarize_movement_evidence(
            self.make_track([0.0, -2.0, -4.0, -2.0, 0.0])
        )
        self.assertEqual(result["diagnostic_state"], "abstain")
        self.assertIsNone(result["movement_label"])
        self.assertEqual(result["abstention_reason"], "thresholds_not_calibrated")

    def test_insufficient_or_silent_evidence_has_specific_abstention_reason(self):
        short = summarize_movement_evidence(self.make_track([0.0, 1.0]))
        silent = summarize_movement_evidence(
            self.make_track([0.0, 1.0, 2.0], rms=[0.0, 0.0, 0.0])
        )
        self.assertEqual(short["abstention_reason"], "insufficient_valid_signal_windows")
        self.assertEqual(silent["abstention_reason"], "insufficient_valid_signal_windows")
        self.assertIsNone(silent["movement_label"])


if __name__ == "__main__":
    unittest.main()
