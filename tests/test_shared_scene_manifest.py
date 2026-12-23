import unittest

from specialists.shared.scene_manifest import assert_same_scene, validate_scene_manifest


def record(specialist):
    return {
        "scene_id": "scene-0001",
        "analysis_id": "analysis-0001",
        "audio_sha256": "a" * 64,
        "sample_rate_hz": 48000,
        "channels": 2,
        "duration_seconds": 12.0,
        "split": "test",
        "specialist_versions": {specialist: "0.1.0"},
    }


class SharedSceneManifestTests(unittest.TestCase):
    def test_accepts_identical_waveform_across_specialists(self):
        assert_same_scene([record("bass_character"), record("rhythm_percussion"),
                           record("tonal_harmonic"), record("spatial_production")])

    def test_rejects_waveform_mismatch(self):
        other = record("spatial_production")
        other["audio_sha256"] = "b" * 64
        with self.assertRaises(ValueError):
            assert_same_scene([record("bass_character"), other])

    def test_rejects_analysis_or_split_mismatch(self):
        other = record("rhythm_percussion")
        other["split"] = "train"
        with self.assertRaises(ValueError):
            assert_same_scene([record("bass_character"), other])

    def test_rejects_duplicate_specialist(self):
        with self.assertRaises(ValueError):
            assert_same_scene([record("bass_character"), record("bass_character")])

    def test_rejects_audio_paths_and_target_leakage(self):
        item = record("bass_character")
        item["audio_path"] = "/tmp/private.wav"
        with self.assertRaises(ValueError):
            validate_scene_manifest(item)

    def test_rejects_nonfinite_duration(self):
        item = record("bass_character")
        item["duration_seconds"] = float("nan")
        with self.assertRaises(ValueError):
            validate_scene_manifest(item)

    def test_rejects_invalid_digest(self):
        item = record("bass_character")
        item["audio_sha256"] = "not-a-digest"
        with self.assertRaises(ValueError):
            validate_scene_manifest(item)


    def test_malformed_split_type_raises_value_error(self):
        item = record("bass_character")
        item["split"] = ["test"]
        with self.assertRaisesRegex(ValueError, "split"):
            validate_scene_manifest(item)

    def test_non_string_specialist_version_key_is_rejected(self):
        item = record("bass_character")
        item["specialist_versions"] = {("bass_character",): "0.1.0"}
        with self.assertRaisesRegex(ValueError, "unknown specialist"):
            validate_scene_manifest(item)


if __name__ == "__main__":
    unittest.main()
