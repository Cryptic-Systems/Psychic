import math
import unittest

from specialists.rhythm_percussion.features import (
    SCHEMA_VERSION,
    extract_rhythm_features,
)


def click_train(sample_rate=8000, duration=8.0, period=0.5):
    count = int(sample_rate * duration)
    audio = [0.0] * count
    width = max(2, int(0.008 * sample_rate))
    for start in range(0, count, int(period * sample_rate)):
        for offset in range(width):
            if start + offset < count:
                audio[start + offset] = 0.8 * math.exp(-offset / max(1, width / 3))
    return audio


class RhythmFeatureTests(unittest.TestCase):
    def test_periodic_click_train_has_recoverable_envelope_periodicity(self):
        result = extract_rhythm_features(click_train(), 8000, 256, 64)
        self.assertEqual(result["schema_version"], SCHEMA_VERSION)
        self.assertEqual(result["status"], "valid")
        features = result["features"]
        self.assertGreater(features["rhythm_percussion.onset_density_hz"], 0.5)
        self.assertGreater(features["rhythm_percussion.pulse_periodicity"], 0.1)
        self.assertIsNotNone(features["rhythm_percussion.pulse_rate_hz"])
        self.assertAlmostEqual(features["rhythm_percussion.pulse_rate_hz"], 2.0, delta=0.35)

    def test_silence_abstains_instead_of_inventing_features(self):
        result = extract_rhythm_features([0.0] * 8192, 8000, 256, 64)
        self.assertEqual(result["status"], "abstained")
        self.assertEqual(result["abstention_reason"], "silence_or_below_floor")
        self.assertIsNone(result["features"])

    def test_short_clip_abstains(self):
        result = extract_rhythm_features([0.1] * 100, 8000, 256, 64)
        self.assertEqual(result["abstention_reason"], "insufficient_support")
        self.assertIsNone(result["features"])

    def test_invalid_samples_and_parameters_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            extract_rhythm_features([0.0, float("nan")], 8000)
        with self.assertRaisesRegex(ValueError, "sample_rate"):
            extract_rhythm_features([0.0] * 4096, float("inf"))
        with self.assertRaisesRegex(ValueError, "hop_size"):
            extract_rhythm_features([0.0] * 4096, 8000, 256, 512)

    def test_extreme_integer_samples_are_rejected_cleanly(self):
        with self.assertRaisesRegex(ValueError, "finite"):
            extract_rhythm_features([10 ** 10000], 8000)

    def test_schema_does_not_claim_instrument_identity(self):
        result = extract_rhythm_features(click_train(), 8000, 256, 64)
        self.assertEqual(result["status"], "valid")
        self.assertNotIn("kick_dominant", result["features"])
        self.assertNotIn("snare_backbeat_dominant", result["features"])
        self.assertIn("measurement_notes", result)


if __name__ == "__main__":
    unittest.main()
