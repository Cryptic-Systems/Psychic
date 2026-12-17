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
