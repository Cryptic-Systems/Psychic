import json
import tempfile
import unittest
from pathlib import Path

try:
    from .generator import SceneConfig
    from .source_references import render_source_references
    from .temporal_diagnostics import analyze_temporal_reference_directory
except ImportError:
    from generator import SceneConfig
    from source_references import render_source_references
    from temporal_diagnostics import analyze_temporal_reference_directory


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
            self.assertGreater(moving_track["mean_absolute_ild_step_db"],
                                fixed_track["mean_absolute_ild_step_db"] + 0.5)
            self.assertEqual(fixed_track["interpretation"],
                "independent spatial/content change proxies; not a movement classifier")
            self.assertEqual(moving_result["observability"]["movement_vs_content_causality"],
                "not_observable_from_proxies_alone")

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
