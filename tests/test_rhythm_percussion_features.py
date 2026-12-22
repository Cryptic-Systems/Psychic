import math
import unittest

from specialists.rhythm_percussion.features import (
    SCHEMA_VERSION,
    extract_rhythm_features,
    to_shared_evidence_record,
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
        # Envelope autocorrelation can select a stable subharmonic; this
        # baseline checks broad periodic structure, not exact beat tracking.
        self.assertGreaterEqual(features["rhythm_percussion.pulse_rate_hz"], 0.9)
        self.assertLessEqual(features["rhythm_percussion.pulse_rate_hz"], 2.2)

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

    def test_valid_measurements_adapt_to_shared_contract_without_confidence_claims(self):
        result = extract_rhythm_features(click_train(), 8000, 256, 64)
        record = to_shared_evidence_record(result, "rhythm-scene-001")
        self.assertEqual(record["specialist_id"], "rhythm_percussion")
        self.assertEqual(len(record["evidence"]), 9)
        self.assertIn("rhythm_percussion.spectral_flux_peak",
                      {item["name"] for item in record["evidence"]})
        self.assertTrue(all(item["provenance"]["origin"] == "measured"
                            for item in record["evidence"]))
        self.assertTrue(all("confidence" not in item for item in record["evidence"]))

    def test_abstention_adapts_without_fabricating_zero_features(self):
        result = extract_rhythm_features([0.0] * 8192, 8000, 256, 64)
        record = to_shared_evidence_record(result, "rhythm-silence-001")
        self.assertEqual(len(record["evidence"]), 1)
        self.assertEqual(record["evidence"][0]["status"], "abstained")
        self.assertIsNone(record["evidence"][0]["value"])

    def test_gain_scaling_preserves_normalized_rhythm_descriptors(self):
        base = click_train()
        quiet = [sample * 0.25 for sample in base]
        loud = [sample * 2.0 for sample in base]
        baseline = extract_rhythm_features(base, 8000, 256, 64)["features"]
        quiet_features = extract_rhythm_features(quiet, 8000, 256, 64)["features"]
        loud_features = extract_rhythm_features(loud, 8000, 256, 64)["features"]
        for key in ("rhythm_percussion.onset_density_hz",
                    "rhythm_percussion.pulse_periodicity",
                    "rhythm_percussion.pulse_rate_hz"):
            self.assertAlmostEqual(baseline[key], quiet_features[key], delta=1e-9)
            self.assertAlmostEqual(baseline[key], loud_features[key], delta=1e-9)

    def test_periodic_amplitude_modulation_can_mimic_onsets(self):
        # A sustained carrier with smooth 2 Hz amplitude modulation has no
        # discrete percussion attacks, yet the RMS envelope sees periodic rises.
        rate = 8000
        duration = 8.0
        samples = [
            (0.5 + 0.4 * math.sin(2.0 * math.pi * 2.0 * i / rate)) *
            math.sin(2.0 * math.pi * 220.0 * i / rate)
            for i in range(int(rate * duration))
        ]
        result = extract_rhythm_features(samples, rate, 256, 64)
        self.assertEqual(result["status"], "valid")
        self.assertGreater(result["features"]["rhythm_percussion.pulse_periodicity"], 0.1)
        self.assertGreater(result["features"]["rhythm_percussion.onset_density_hz"], 0.5)


    def test_sparse_spectral_flux_separates_impulsive_changes_from_smooth_am(self):
        rate = 8000
        duration = 8.0
        modulated = [
            (0.5 + 0.4 * math.sin(2.0 * math.pi * 2.0 * i / rate)) *
            math.sin(2.0 * math.pi * 220.0 * i / rate)
            for i in range(int(rate * duration))
        ]
        click_features = extract_rhythm_features(
            click_train(rate, duration), rate, 256, 64
        )["features"]
        modulated_features = extract_rhythm_features(
            modulated, rate, 256, 64
        )["features"]
        click_flux = click_features["rhythm_percussion.spectral_flux_peak"]
        modulated_flux = modulated_features["rhythm_percussion.spectral_flux_peak"]
        self.assertTrue(math.isfinite(click_flux))
        self.assertTrue(math.isfinite(modulated_flux))
        self.assertGreater(click_flux, modulated_flux * 1.5)
        self.assertGreaterEqual(
            click_features["rhythm_percussion.detected_spectral_events"], 1
        )

    def test_pitch_glide_can_trigger_spectral_flux_without_percussion(self):
        # A continuous chirp has no discrete drum attacks, but its spectral
        # profile moves through the sparse frequency probes.
        rate = 8000
        duration = 4.0
        count = int(rate * duration)
        samples = []
        phase = 0.0
        for index in range(count):
            t = index / rate
            frequency = 180.0 + 420.0 * t / duration
            phase += 2.0 * math.pi * frequency / rate
            samples.append(0.25 * math.sin(phase))
        result = extract_rhythm_features(samples, rate, 256, 64)
        self.assertEqual(result["status"], "valid")
        features = result["features"]
        self.assertGreater(features["rhythm_percussion.spectral_flux_peak"], 0.0)
        # This is an intentional confound: spectral change is not proof of
        # percussion, so flux must remain evidence rather than a class label.
        self.assertGreaterEqual(
            features["rhythm_percussion.detected_spectral_events"], 0
        )

    def test_stationary_noise_has_finite_spectral_flux_diagnostics(self):
        # Deterministic pseudo-noise keeps the test reproducible and verifies
        # that noisy spectra remain measurable rather than causing NaNs.
        state = 17
        samples = []
        for _ in range(8000 * 3):
            state = (1103515245 * state + 12345) & 0x7fffffff
            samples.append(((state / 0x7fffffff) * 2.0 - 1.0) * 0.15)
        result = extract_rhythm_features(samples, 8000, 256, 64)
        self.assertEqual(result["status"], "valid")
        features = result["features"]
        self.assertTrue(math.isfinite(features["rhythm_percussion.spectral_flux_peak"]))
        self.assertTrue(math.isfinite(features["rhythm_percussion.spectral_flux_onset_density_hz"]))

    def test_schema_does_not_claim_instrument_identity(self):
        result = extract_rhythm_features(click_train(), 8000, 256, 64)
        self.assertEqual(result["status"], "valid")
        self.assertNotIn("kick_dominant", result["features"])
        self.assertNotIn("snare_backbeat_dominant", result["features"])
        self.assertIn("measurement_notes", result)


if __name__ == "__main__":
    unittest.main()
