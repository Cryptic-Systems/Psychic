import unittest

from specialists.bass_character.evidence_adapter import to_shared_evidence_record as bass_record
from specialists.rhythm_percussion.features import (
    extract_rhythm_features,
    to_shared_evidence_record as rhythm_record,
)
from specialists.shared.scene_exchange import assemble_scene_exchange
from specialists.spatial_production.evidence_adapter import to_shared_evidence_record as spatial_record
from specialists.tonal_harmonic.evidence_adapter import to_shared_evidence_record as tonal_record


ANALYSIS_ID = "low-support-analysis"


def _manifest():
    return {
        "scene_id": "low-support-scene",
        "analysis_id": ANALYSIS_ID,
        "audio_sha256": "d" * 64,
        "sample_rate_hz": 48000,
        "channels": 2,
        "duration_seconds": 8.0,
        "split": "diagnostic",
        "specialist_versions": {
            "bass_character": "bass-test",
            "rhythm_percussion": "rhythm-test",
            "tonal_harmonic": "tonal-harmonic-evidence-0.2.0",
            "spatial_production": "spatial-test",
        },
    }


class FourSpecialistLowSupportExchangeTests(unittest.TestCase):
    def test_all_specialists_preserve_abstention_in_one_no_fusion_exchange(self):
        bass = bass_record(
            {"sufficient_data": False},
            ANALYSIS_ID,
            {"observations": 0, "coverage": 0.0},
            specialist_version="bass-test",
        )

        rhythm_result = extract_rhythm_features([0.0] * 1024, 24000)
        rhythm = rhythm_record(rhythm_result, ANALYSIS_ID, specialist_version="rhythm-test")

        frame = {
            "frame_index": 3,
            "start_seconds": 3 * 4096 / 48000,
            "end_seconds": (3 * 4096 + 8192) / 48000,
            "sample_rate_hz": 48000.0,
            "fft_size": 8192,
            "hop_size": 4096,
            "window_id": "hann-symmetric-n-minus-one",
            "psd_normalization": "one-sided-power-per-hz-window-energy",
            "psd_reference": "research-radix2-fft-v1",
        }
        tonal = tonal_record(
            {
                "bands": [{
                    "status": "silence_or_below_floor",
                    "valid_bin_count": 0,
                    "expected_bin_count": 12,
                } for _ in range(24)],
                "harmonicity": {
                    "status": "silence_or_below_floor",
                    "candidate_fundamental_hz": 0.0,
                    "harmonic_peak_power_fraction": 0.0,
                    "detected_peak_count": 0,
                    "matched_harmonic_count": 0,
                    "maximum_harmonic_index": 0,
                },
            },
            ANALYSIS_ID,
            frame,
        )

        spatial = spatial_record(
            {"feature_schema_version": "0.6.0", "features": {}},
            ANALYSIS_ID,
            {
                "observations": 0,
                "coverage": 0.0,
                "reference": "spatial-feature-extractor-low-support-test",
            },
            specialist_version="spatial-test",
        )

        records = [bass, rhythm, tonal, spatial]
        spatial["specialist_version"] = "unexpected-version"
        with self.assertRaisesRegex(ValueError, "specialist_version does not match"):
            assemble_scene_exchange(_manifest(), records)
        spatial["specialist_version"] = "spatial-test"
        result = assemble_scene_exchange(_manifest(), records)

        self.assertFalse(result["fusion_performed"])
        self.assertEqual(result["exchange"]["participating_specialists"], [
            "bass_character", "rhythm_percussion", "tonal_harmonic", "spatial_production"
        ])
        self.assertEqual(result["exchange"]["missing_specialists"], [])
        for record in result["exchange"]["records"]:
            self.assertTrue(record["evidence"])
            self.assertTrue(all(item["value"] is None for item in record["evidence"]))
            self.assertTrue(all(item["status"] in {
                "insufficient_support", "abstained"
            } for item in record["evidence"]))


if __name__ == "__main__":
    unittest.main()
