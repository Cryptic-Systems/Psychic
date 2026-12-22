import math
import unittest

from specialists.rhythm_percussion.features import (
    extract_rhythm_features,
    to_shared_evidence_record,
)


class RhythmLowSupportTests(unittest.TestCase):
    def test_short_waveform_abstains_through_shared_adapter(self):
        result = extract_rhythm_features([0.1] * 1024, 24000)
        self.assertEqual(result["status"], "abstained")
        self.assertEqual(result["abstention_reason"], "insufficient_support")
        self.assertIsNone(result["features"])

        record = to_shared_evidence_record(result, "short-scene")
        self.assertEqual(record["specialist_id"], "rhythm_percussion")
        self.assertEqual(len(record["evidence"]), 1)
        item = record["evidence"][0]
        self.assertEqual(item["status"], "abstained")
        self.assertIsNone(item["value"])
        self.assertEqual(item["support"], {"observations": 0, "coverage": 0.0})

    def test_silence_abstains_instead_of_emitting_zero_rhythm_features(self):
        result = extract_rhythm_features([0.0] * (1024 * 8), 24000)
        self.assertEqual(result["status"], "abstained")
        self.assertEqual(result["abstention_reason"], "silence_or_below_floor")

        record = to_shared_evidence_record(result, "silent-scene")
        self.assertTrue(all(item["status"] == "abstained" for item in record["evidence"]))
        self.assertTrue(all(item["value"] is None for item in record["evidence"]))

    def test_constant_nonzero_signal_abstains_when_no_envelope_onsets_exist(self):
        samples = [0.1 * math.sin(2.0 * math.pi * 750.0 * index / 24000.0)
                   for index in range(1024 * 8)]
        result = extract_rhythm_features(samples, 24000)
        self.assertEqual(result["status"], "abstained")
        self.assertEqual(result["abstention_reason"], "no_envelope_onsets")

        record = to_shared_evidence_record(result, "steady-scene")
        self.assertEqual(record["evidence"][0]["status"], "abstained")
        self.assertIsNone(record["evidence"][0]["value"])


if __name__ == "__main__":
    unittest.main()
