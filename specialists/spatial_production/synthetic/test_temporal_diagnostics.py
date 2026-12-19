import json
import tempfile
import unittest
from pathlib import Path

try:
    from .generator import SceneConfig
    from .source_references import render_source_references
    from .temporal_diagnostics import analyze_temporal_reference_directory
    from .movement_evidence import summarize_movement_evidence
except ImportError:
    from generator import SceneConfig
    from source_references import render_source_references
    from temporal_diagnostics import analyze_temporal_reference_directory
    from movement_evidence import summarize_movement_evidence


class TemporalDiagnosticsTests(unittest.TestCase):
    def test_temporal_pair_series_are_aligned_and_qualified(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = Path(tmp) / "refs"
            render_source_references(SceneConfig(
                duration_s=1.0, source_count=2,
                source_pan_offsets=(-0.7, 0.7),
                source_movement_extents=(0.0, 0.5)), refs)
            result = analyze_temporal_reference_directory(refs)
            self.assertGreater(result["window_count"], 1)
            self.assertEqual(len(result["pairs"]), 1)
            pair = result["pairs"][0]
            self.assertEqual(len(pair["spectral_similarity_by_window"]),
                             result["window_count"])
            self.assertEqual(len(pair["absolute_ild_distance_db_by_window"]),
                             result["window_count"])
            self.assertEqual(result["observability"]["temporal_masking"],
                "not_observable_without_validated_psychoacoustic_model_or_listening")
            json.dumps(result)

    def test_fixed_pan_content_change_and_moving_source_are_reported_separately(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixed = Path(tmp) / "fixed"
            moving = Path(tmp) / "moving"
            render_source_references(SceneConfig(
                duration_s=2.0, source_count=1, source_kinds=("percussive",),
                source_pan_offsets=(-0.6,), source_movement_extents=(0.0,)), fixed)
            render_source_references(SceneConfig(
                duration_s=2.0, source_count=1, source_kinds=("harmonic",),
                source_pan_offsets=(-0.6,), source_movement_extents=(0.7,)), moving)
            fixed_result = analyze_temporal_reference_directory(fixed)
            moving_result = analyze_temporal_reference_directory(moving)
            fixed_track = fixed_result["source_tracks"][0]
            moving_track = moving_result["source_tracks"][0]
            self.assertGreater(len(fixed_track["ild_db_by_window"]), 2)
            self.assertEqual(len(moving_track["ild_db_by_window"]),
                             moving_result["window_count"])
            self.assertIsNotNone(fixed_track["mean_absolute_ild_step_db"])
            self.assertIsNotNone(moving_track["mean_absolute_ild_step_db"])
            fixed_evidence = fixed_track["movement_evidence"]
            moving_evidence = moving_track["movement_evidence"]
            self.assertEqual(fixed_evidence["diagnostic_state"], "abstain")
            self.assertEqual(moving_evidence["diagnostic_state"], "abstain")
            self.assertIsNone(moving_evidence["movement_label"])
            self.assertEqual(moving_evidence["abstention_reason"], "thresholds_not_calibrated")
            self.assertGreater(
                moving_evidence["spatial_change_evidence"]["pan_position_p90_p10_range"],
                fixed_evidence["spatial_change_evidence"]["pan_position_p90_p10_range"] + 0.05)
            self.assertIsNotNone(fixed_evidence["content_change_evidence"]["mean_adjacent_spectral_similarity"])
            self.assertGreater(moving_track["mean_absolute_ild_step_db"],
                                fixed_track["mean_absolute_ild_step_db"] + 0.5)
            self.assertEqual(fixed_track["interpretation"],
                "independent spatial/content change proxies; not a movement classifier")
            self.assertEqual(moving_result["observability"]["movement_vs_content_causality"],
                "not_observable_from_proxies_alone")

    def test_low_energy_track_abstains_for_insufficient_signal(self):
        result = summarize_movement_evidence({
            "ild_db_by_window": [None, None, None],
            "rms_by_window": [0.0, 0.0, 0.0],
            "adjacent_spectral_similarity": [None, None, None],
        })
        self.assertEqual(result["diagnostic_state"], "abstain")
        self.assertEqual(result["abstention_reason"], "insufficient_valid_signal_windows")
        self.assertIsNone(result["movement_label"])
        self.assertIsNone(result["spatial_change_evidence"]["pan_position_p90_p10_range"])

    def test_invalid_rms_windows_are_filtered_and_force_abstention(self):
        result = summarize_movement_evidence({
            "ild_db_by_window": [0.0, 1.0, 2.0, 3.0],
            "rms_by_window": [float("nan"), float("inf"), -1.0],
            "adjacent_spectral_similarity": [0.9, 0.8, 0.7],
        })
        self.assertEqual(result["diagnostic_state"], "abstain")
        self.assertEqual(result["abstention_reason"], "insufficient_valid_signal_windows")
        self.assertEqual(result["content_change_evidence"]["valid_rms_windows"], 0)
        self.assertIsNone(result["content_change_evidence"]["rms_coefficient_of_variation"])

    def test_fixed_pan_content_and_level_changes_never_emit_movement_label(self):
        result = summarize_movement_evidence({
            "ild_db_by_window": [2.0, 2.0, 2.0, 2.0, 2.0],
            "rms_by_window": [0.02, 0.08, 0.01, 0.09, 0.02],
            "adjacent_spectral_similarity": [None, 0.2, 0.3, 0.15, 0.25],
        })
        self.assertEqual(result["diagnostic_state"], "abstain")
        self.assertIsNone(result["movement_label"])
        self.assertEqual(
            result["spatial_change_evidence"]["pan_position_p90_p10_range"], 0.0)
        self.assertIsNotNone(
            result["content_change_evidence"]["rms_coefficient_of_variation"])

    def test_rejects_window_longer_than_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = Path(tmp) / "refs"
            render_source_references(SceneConfig(duration_s=0.2, source_count=1), refs)
            with self.assertRaises(ValueError):
                analyze_temporal_reference_directory(refs, window_s=1.0)

    def test_rejects_invalid_hop(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = Path(tmp) / "refs"
            render_source_references(SceneConfig(duration_s=0.2, source_count=1), refs)
            with self.assertRaises(ValueError):
                analyze_temporal_reference_directory(refs, hop_s=0)


if __name__ == "__main__":
    unittest.main()
