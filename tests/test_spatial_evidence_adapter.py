import unittest

from specialists.spatial_production.evidence_adapter import to_shared_evidence_record


class SpatialEvidenceAdapterTests(unittest.TestCase):
    def setUp(self):
        names = (
            "mid_side_energy_ratio_db interchannel_correlation channel_balance_db_left_over_right "
            "ild_mean_db ild_std_db ild_range_db ild_mean_absolute_step_db ild_linear_slope_db_per_s pan_position_std pan_position_p90_p10_range "
            "pan_total_variation pan_directional_consistency pan_direction_reversals "
            "pan_autocorrelation_peak pan_autocorrelation_peak_lag_windows "
            "content_zero_crossing_rate content_crest_factor_db content_rms_envelope_cv "
            "content_transient_ratio content_spectral_flatness content_spectral_centroid_hz"
        ).split()
        self.extraction = {"feature_schema_version": "0.6.0",
                           "features": {name: 1.0 for name in names}}
        self.support = {"observations": 160, "coverage": 0.9,
                        "reference": "spatial-feature-extractor-0.6.0:test-fixture"}

    def test_serializes_all_audio_measurements_as_dsp_proxies(self):
        record = to_shared_evidence_record(self.extraction, "scene-1", self.support)
        self.assertEqual(record["specialist_id"], "spatial_production")
        self.assertEqual(len(record["evidence"]), 21)
        self.assertTrue(all(item["status"] == "valid" for item in record["evidence"]))
        self.assertTrue(all(item["provenance"]["origin"] == "dsp_proxy" for item in record["evidence"]))

    def test_missing_measurements_abstain_not_zero(self):
        record = to_shared_evidence_record({"features": {"ild_mean_db": 0.0}}, "scene-2", self.support)
        missing = next(item for item in record["evidence"] if item["name"].endswith("pan_total_variation"))
        self.assertEqual(missing["status"], "insufficient_support")
        self.assertIsNone(missing["value"])

    def test_support_reference_is_mandatory(self):
        with self.assertRaises(ValueError):
            to_shared_evidence_record(self.extraction, "scene-3", {})

    def test_zero_coverage_abstains(self):
        support = dict(self.support, coverage=0.0)
        record = to_shared_evidence_record(self.extraction, "scene-4", support)
        self.assertTrue(all(item["value"] is None for item in record["evidence"]))


if __name__ == "__main__":
    unittest.main()
