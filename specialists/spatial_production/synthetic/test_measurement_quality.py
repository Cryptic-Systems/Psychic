import json
import tempfile
import unittest
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .measurement_quality import audit_manifest, summarize_measurement_quality
except ImportError:
    from generator import SceneConfig, render_scene
    from measurement_quality import audit_manifest, summarize_measurement_quality


class MeasurementQualityTests(unittest.TestCase):
    def test_quality_indicators_report_coverage_without_calibrated_class(self):
        measured = {
            "duration_s": 0.4,
            "pan_trajectory_ild_proxy": [
                {"start_s": 0.0, "window_rms": 0.2, "valid": True},
                {"start_s": 0.1, "window_rms": 0.01, "valid": False},
                {"start_s": 0.2, "window_rms": 0.18, "valid": True},
                {"start_s": 0.3, "window_rms": 0.0, "valid": False},
            ],
        }
        result = summarize_measurement_quality(measured)
        self.assertEqual(result["classification"], "not_calibrated")
        self.assertEqual(result["valid_window_count"], 2)
        self.assertEqual(result["total_window_count"], 4)
        self.assertEqual(result["valid_window_fraction"], 0.5)
        self.assertEqual(result["longest_invalid_run_windows"], 1)
        self.assertFalse(result["trajectory_summary_supported"])

    def test_trajectory_span_fraction_is_bounded_by_scene_duration(self):
        measured = {
            "duration_s": 1.0,
            "pan_trajectory_ild_proxy": [
                {"start_s": 0.0, "window_rms": 0.2, "valid": True},
                {"start_s": 0.6, "window_rms": 0.2, "valid": True},
                {"start_s": 1.0, "window_rms": 0.2, "valid": True},
            ],
        }
        result = summarize_measurement_quality(measured)
        self.assertEqual(result["valid_trajectory_span_s"], 1.0)
        self.assertEqual(result["valid_trajectory_span_fraction"], 1.0)

    def test_quality_audit_is_metadata_only_and_groups_report_only_strata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wav = root / "scene.wav"
            manifest = root / "manifest.jsonl"
            render_scene(SceneConfig(
                seed=19, duration_s=0.8, source_count=1,
                movement_extent=0.1, stereo_width=0.4,
                source_kinds=("noise",),
            ), wav)
            manifest.write_text(json.dumps({
                "scene_id": "scene-1", "split": "train",
                "audio_file": "scene.wav",
                "config": {"stereo_width": 0.4, "source_level_db": -6.0},
                "nuisance_settings": {"source_kind": "noise"},
            }) + "\n", encoding="utf-8")
            report = audit_manifest(manifest, root)
            self.assertEqual(report["record_count"], 1)
            self.assertFalse(report["quality_thresholds_calibrated"])
            self.assertFalse(report["quality_metrics_are_model_inputs"])
            self.assertIn("all", report["groups"])
            self.assertIn("source_kind:noise", report["groups"])
            self.assertIn("stereo_width_band:medium", report["groups"])
            self.assertEqual(report["groups"]["all"]["scene_count"], 1)

    def test_rejects_audio_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / "manifest.jsonl"
            manifest.write_text(json.dumps({
                "scene_id": "escape", "split": "train",
                "audio_file": "../outside.wav",
            }) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                audit_manifest(manifest, root)


if __name__ == "__main__":
    unittest.main()
