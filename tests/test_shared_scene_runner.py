import os
import unittest

from specialists.shared.shared_scene_runner import run_shared_scene


class SharedSceneRunnerTests(unittest.TestCase):
    def test_two_specialists_analyze_one_identified_ephemeral_waveform(self):
        result = run_shared_scene(seed=731)
        self.assertEqual(result["participating_specialists"], [
            "rhythm_percussion", "spatial_production"
        ])
        self.assertEqual(result["missing_specialists"], [
            "bass_character", "tonal_harmonic"
        ])
        self.assertFalse(result["fusion_performed"])
        self.assertEqual(result["evidence_record_count"], 2)
        self.assertEqual(len(result["scene"]["audio_sha256"]), 64)
        self.assertEqual(result["scene"]["channels"], 2)
        self.assertFalse(result["audio_artifact_retained"])
        self.assertFalse(result["construction_truth_used_as_features"])

    @unittest.skipUnless(os.environ.get("PSYCHIC_BASS_WAV_BRIDGE"),
                         "native Bass WAV bridge is only available in CMake integration tests")
    def test_bass_consumes_exact_shared_scene_wav(self):
        result = run_shared_scene(
            seed=731, bass_bridge_path=os.environ["PSYCHIC_BASS_WAV_BRIDGE"]
        )
        self.assertEqual(result["participating_specialists"], [
            "bass_character", "rhythm_percussion", "spatial_production"
        ])
        self.assertEqual(result["missing_specialists"], ["tonal_harmonic"])
        self.assertEqual(result["evidence_record_count"], 3)
        self.assertFalse(result["fusion_performed"])
        self.assertFalse(result["audio_artifact_retained"])
        self.assertFalse(result["construction_truth_used_as_features"])
    @unittest.skipUnless(
        os.environ.get("PSYCHIC_BASS_WAV_BRIDGE") and
        os.environ.get("PSYCHIC_TONAL_WAV_BRIDGE"),
        "native Bass and research Tonal bridges are only available in CMake integration tests")
    def test_four_specialists_exchange_evidence_from_same_wav(self):
        result = run_shared_scene(
            seed=731,
            bass_bridge_path=os.environ["PSYCHIC_BASS_WAV_BRIDGE"],
            tonal_bridge_path=os.environ["PSYCHIC_TONAL_WAV_BRIDGE"],
        )
        self.assertEqual(result["participating_specialists"], [
            "bass_character", "rhythm_percussion",
            "tonal_harmonic", "spatial_production",
        ])
        self.assertEqual(result["missing_specialists"], [])
        self.assertEqual(result["evidence_record_count"], 4)
        self.assertFalse(result["fusion_performed"])
        self.assertFalse(result["audio_artifact_retained"])
        self.assertFalse(result["construction_truth_used_as_features"])
        self.assertEqual(result["tonal_psd_reference"], "radix2-fft-research-bridge-v1")
        self.assertIsInstance(result["tonal_frame_index"], int)

    def test_same_seed_is_byte_deterministic(self):
        first = run_shared_scene(seed=991)
        second = run_shared_scene(seed=991)
        self.assertEqual(first["scene"]["audio_sha256"], second["scene"]["audio_sha256"])

    def test_invalid_split_is_rejected_before_render(self):
        with self.assertRaisesRegex(ValueError, "split"):
            run_shared_scene(split="production")


if __name__ == "__main__":
    unittest.main()
