import unittest

from specialists.bass_character.evidence_adapter import to_shared_evidence_record


class BassEvidenceAdapterTests(unittest.TestCase):
    def setUp(self):
        self.report = {
            "sufficient_data": True,
            "deep_band_prominence_db": -4.0,
            "upper_bass_prominence_db": -12.0,
            "spectral_separation_db": 8.0,
            "crest_p90_db": 9.0,
            "high_crest_seconds_ratio": 0.04,
            "character": "DeepSubDominant",
            "confidence": 0.8,
        }
        self.support = {"observations": 100, "coverage": 0.95}

    def test_serializes_numeric_track_measurements_only(self):
        record = to_shared_evidence_record(self.report, "scene-1", self.support)
        self.assertEqual(record["specialist_id"], "bass_character")
        self.assertEqual(len(record["evidence"]), 5)
        self.assertTrue(all(x["status"] == "valid" for x in record["evidence"]))
        self.assertTrue(all(x["time_scope"] == {"kind": "track"} for x in record["evidence"]))
        serialized = str(record)
        self.assertNotIn("DeepSubDominant", serialized)
        self.assertNotIn("\"confidence\"", serialized)
        self.assertNotIn("0.8", serialized)

    def test_insufficient_report_abstains(self):
        report = dict(self.report, sufficient_data=False)
        record = to_shared_evidence_record(report, "scene-2", self.support)
        self.assertTrue(all(x["value"] is None for x in record["evidence"]))
        self.assertTrue(all(x["status"] == "insufficient_support" for x in record["evidence"]))

    def test_missing_support_rejects_instead_of_guessing(self):
        with self.assertRaises(ValueError):
            to_shared_evidence_record(self.report, "scene-3", {})

    def test_nonfinite_measurement_abstains(self):
        report = dict(self.report, deep_band_prominence_db=float("nan"))
        record = to_shared_evidence_record(report, "scene-4", self.support)
        item = next(x for x in record["evidence"] if x["name"].endswith("deep_band_prominence_db"))
        self.assertEqual(item["status"], "insufficient_support")
        self.assertIsNone(item["value"])


if __name__ == "__main__":
    unittest.main()
