import unittest

from specialists.spatial_production.evidence_adapter import to_shared_evidence_record


class SpatialEvidenceAdapterTests(unittest.TestCase):
    def setUp(self):
        self.extraction = {
            "feature_schema_version": "0.6.0",
            "features": {
                "mid_side_energy_ratio_db": -3.0,
                "interchannel_correlation": 0.7,
                "channel_balance_db_left_over_right": 1.0,
                "ild_mean_db": 2.0,
                "ild_std_db": 0.4,
                "ild_range_db": 1.2,
                "pan_position_std": 0.08,
                "pan_position_p90_p10_range": 0.2,
                "pan_total_variation": 0.5,
                "pan_directional_consistency": 0.4,
                "pan_direction_reversals": 2.0,
                "pan_autocorrelation_peak": 0.6,
                "pan_autocorrelation_peak_lag_windows": 12.0,
                "content_zero_crossing_rate": 0.1,
                "content_crest_factor_db": 8.0,
                "content_rms_envelope_cv": 0.2,
                "content_transient_ratio": 1.1,
                "content_spectral_flatness": 0.3,
                "content_spectral_centroid_hz": 1200.0,
            },
        }
        self.support = {
            "observations": 160,
            "coverage": 0.9,
            "reference": "spatial-feature-extractor-0.6.0:test-fixture",
        }

    def test_serializes_audio_measurements_with_proxy_provenance(self):
        record = to_shared_evidence_record(self.extraction, "scene-1", self.support)
        self.assertEqual(record["specialist_id"], "spatial_production")
        self.assertEqual(len(record["evidence"]), 19)
        self.assertTrue(all(x["status"] == "valid" for x in record["evidence"]))
        self.assertTrue(all(x["provenance"]["origin"] == "dsp_proxy" for x in record["evidence"]))
        self.assertTrue(all(x["provenance"]["reference"] == self.support["reference"] for x in record["evidence"]))

    def test_missing_features_abstain_not_zero(self):
        extraction = {"features": {"ild_mean_db": 0.0}}
        record = to_shared_evidence_record(extraction, "scene-2", self.support)
        missing = next(x for x in record["evidence"] if x["name"].endswith("pan_total_variation"))
        self.assertEqual(missing["status"], "insufficient_support")
        self.assertIsNone(missing["value"])

    def test_support_is_required(self):
        with self.assertRaises(ValueError):
            to_shared_evidence_record(self.extraction, "scene-3", {})

    def test_zero_coverage_abstains(self):
        support = dict(self.support, coverage=0.0)
        record = to_shared_evidence_record(self.extraction, "scene-4", support)
        self.assertTrue(all(x["value"] is None for x in record["evidence"]))


if __name__ == "__main__":
    unittest.main()
