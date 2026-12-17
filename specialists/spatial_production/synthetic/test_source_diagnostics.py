import json
import tempfile
import unittest
from pathlib import Path

try:
    from .generator import SceneConfig
    from .source_references import render_source_references
    from .source_diagnostics import analyze_reference_directory
except ImportError:
    from generator import SceneConfig
    from source_references import render_source_references
    from source_diagnostics import analyze_reference_directory


class SourceDiagnosticsTests(unittest.TestCase):
    def test_pairwise_diagnostics_report_proxies_and_abstain_perception(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = Path(tmp) / "refs"
            render_source_references(SceneConfig(duration_s=0.5, source_count=3,
                source_pan_offsets=(-0.7, 0.0, 0.7),
                source_kinds=("harmonic", "percussive", "noise")), refs)
            result = analyze_reference_directory(refs)
            self.assertEqual(len(result["sources"]), 3)
            self.assertEqual(len(result["pairs"]), 3)
            self.assertEqual(result["observability"]["perceptual_masking"],
                "not_observable_without_validated_psychoacoustic_model_or_listening")
            self.assertTrue(all("spectral_profile_cosine_similarity" in p
                                for p in result["pairs"]))
            self.assertTrue(all("mean_ild_distance_db" in p
                                for p in result["pairs"]))
            json.dumps(result)
            self.assertIn("low_band_ild_distance_db", result["pairs"][0])
            self.assertIn("high_band_ild_distance_db", result["pairs"][0])

    def test_single_source_has_no_pairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            refs = Path(tmp) / "refs"
            render_source_references(SceneConfig(duration_s=0.2, source_count=1), refs)
            result = analyze_reference_directory(refs)
            self.assertEqual(result["pairs"], [])


if __name__ == "__main__":
    unittest.main()
