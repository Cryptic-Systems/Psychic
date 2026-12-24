import unittest

from specialists.shared.evidence_contract import validate_evidence_record
from specialists.tonal_harmonic.evidence_adapter import (
    SPECIALIST_VERSION,
    to_shared_evidence_record,
)


def _frame():
    return {
        "frame_index": 3,
        "start_seconds": 0.256,
        "end_seconds": 0.4266666666666667,
        "sample_rate_hz": 48000.0,
        "fft_size": 8192,
        "hop_size": 4096,
        "window_id": "hann-symmetric-n-minus-one",
        "psd_normalization": "one-sided-power-per-hz-window-energy",
        "psd_reference": "research-radix2-fft-v1",
    }


def _result():
    bands = []
    for index in range(24):
        bands.append({
            "status": "valid",
            "valid_bin_count": 12,
            "expected_bin_count": 12,
            "partial_spectral_flatness": 0.2 + index / 100.0,
            "peak_prominence_db": 18.0 + index,
            "peak_energy_concentration": 0.4,
            "peak_frequency_hz": 500.0 + index * 100.0,
        })
    return {
        "bands": bands,
        "harmonicity": {
            "status": "valid",
            "candidate_fundamental_hz": 220.0,
            "harmonic_peak_power_fraction": 0.82,
            "detected_peak_count": 8,
            "matched_harmonic_count": 6,
            "maximum_harmonic_index": 7,
        },
    }


class TonalEvidenceAdapterTests(unittest.TestCase):
    def test_serializes_frame_scoped_bark_measurements_with_psd_provenance(self):
        record = to_shared_evidence_record(_result(), "analysis-tonal", _frame())
        validate_evidence_record(record)
        self.assertEqual(record["specialist_id"], "tonal_harmonic")
        self.assertEqual(record["specialist_version"], SPECIALIST_VERSION)
        self.assertEqual(len(record["evidence"]), 24 * 4 + 5)
        item = record["evidence"][0]
        self.assertEqual(item["time_scope"]["kind"], "frame")
        self.assertEqual(item["time_scope"]["frame_index"], 3)
        self.assertEqual(item["support"], {"observations": 12, "coverage": 1.0})
        self.assertEqual(item["provenance"]["origin"], "dsp_proxy")
        self.assertIn("hann-symmetric-n-minus-one", item["provenance"]["reference"])
        self.assertIsNone(item["confidence"])
        harmonic = record["evidence"][-5]
        self.assertEqual(harmonic["name"], "tonal_harmonic.harmonicity.candidate_fundamental_hz")
        self.assertEqual(harmonic["value"], 220.0)
        self.assertEqual(harmonic["support"], {"observations": 8, "coverage": 0.75})
        self.assertIn("estimator=harmonic-comb-v1", harmonic["provenance"]["reference"])

    def test_non_valid_extractor_statuses_remain_null_and_explicit(self):
        result = _result()
        result["bands"][0]["status"] = "insufficient_bins"
        result["bands"][1]["status"] = "silence_or_below_floor"
        result["bands"][2]["status"] = "not_observable"
        result["bands"][2]["valid_bin_count"] = 0
        result["bands"][2]["expected_bin_count"] = 0
        record = to_shared_evidence_record(result, "analysis-tonal", _frame())
        validate_evidence_record(record)
        first_band = record["evidence"][:4]
        self.assertTrue(all(item["value"] is None for item in first_band))
        self.assertTrue(all(item["status"] == "insufficient_support" for item in first_band))
        self.assertTrue(all(item["status"] == "abstained" for item in record["evidence"][4:8]))
        self.assertTrue(all(item["status"] == "not_observable" for item in record["evidence"][8:12]))
        self.assertTrue(all(item["support"] == {"observations": 0, "coverage": 0.0}
                            for item in record["evidence"][8:12]))

    def test_missing_window_or_normalization_metadata_is_rejected(self):
        frame = _frame()
        del frame["window_id"]
        with self.assertRaisesRegex(ValueError, "PSD metadata"):
            to_shared_evidence_record(_result(), "analysis-tonal", frame)

    def test_invalid_frame_timing_is_rejected(self):
        frame = _frame()
        frame["end_seconds"] = frame["start_seconds"]
        with self.assertRaisesRegex(ValueError, "time bounds"):
            to_shared_evidence_record(_result(), "analysis-tonal", frame)

    def test_frame_time_must_match_declared_fft_and_hop(self):
        frame = _frame()
        frame["hop_size"] = 2048
        with self.assertRaisesRegex(ValueError, "frame timing"):
            to_shared_evidence_record(_result(), "analysis-tonal", frame)

    def test_valid_measurement_must_be_finite(self):
        result = _result()
        result["bands"][4]["peak_prominence_db"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            to_shared_evidence_record(result, "analysis-tonal", _frame())

    def test_bin_support_cannot_exceed_expected_bins(self):
        result = _result()
        result["bands"][3]["valid_bin_count"] = 13
        with self.assertRaisesRegex(ValueError, "bin support"):
            to_shared_evidence_record(result, "analysis-tonal", _frame())

    def test_harmonicity_abstention_is_preserved_without_numeric_values(self):
        result = _result()
        result["harmonicity"].update({
            "status": "insufficient_harmonics",
            "candidate_fundamental_hz": 0.0,
            "harmonic_peak_power_fraction": 0.0,
            "matched_harmonic_count": 0,
            "maximum_harmonic_index": 0,
        })
        record = to_shared_evidence_record(result, "analysis-tonal", _frame())
        validate_evidence_record(record)
        harmonic = record["evidence"][-5:]
        self.assertTrue(all(item["status"] == "insufficient_support" for item in harmonic))
        self.assertTrue(all(item["value"] is None for item in harmonic))

    def test_missing_harmonicity_result_is_rejected(self):
        result = _result()
        del result["harmonicity"]
        with self.assertRaisesRegex(ValueError, "harmonicity result"):
            to_shared_evidence_record(result, "analysis-tonal", _frame())

    def test_empty_analysis_identity_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "analysis_id"):
            to_shared_evidence_record(_result(), " ", _frame())


if __name__ == "__main__":
    unittest.main()
