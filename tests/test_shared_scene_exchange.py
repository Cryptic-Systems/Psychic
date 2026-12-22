import unittest

from specialists.shared.scene_exchange import assemble_scene_exchange


def manifest():
    return {
        "scene_id": "scene-01",
        "analysis_id": "analysis-01",
        "audio_sha256": "c" * 64,
        "sample_rate_hz": 48000,
        "channels": 2,
        "duration_seconds": 8.0,
        "split": "test",
        "specialist_versions": {
            "bass_character": "0.1", "rhythm_percussion": "0.2",
            "tonal_harmonic": "0.1", "spatial_production": "0.1",
        },
    }


def evidence(specialist):
    return {
        "schema_version": "1.0.0",
        "specialist_id": specialist,
        "specialist_version": "0.1",
        "analysis_id": "analysis-01",
        "evidence": [{
            "evidence_id": specialist + ":measurement",
            "name": specialist + ".measurement",
            "value": 1.0,
            "unit": "ratio",
            "status": "valid",
            "time_scope": {"kind": "track"},
            "support": {"observations": 10, "coverage": 1.0},
            "provenance": {"origin": "measured"},
        }],
    }


class SceneExchangeTests(unittest.TestCase):
    def test_assembles_all_four_without_fusion(self):
        records = [evidence(name) for name in (
            "bass_character", "rhythm_percussion", "tonal_harmonic", "spatial_production"
        )]
        result = assemble_scene_exchange(manifest(), records)
        self.assertEqual(result["scene"]["audio_sha256"], "c" * 64)
        self.assertFalse(result["fusion_performed"])
        self.assertEqual(result["exchange"]["participating_specialists"], [
            "bass_character", "rhythm_percussion", "tonal_harmonic", "spatial_production"
        ])

    def test_partial_participation_is_explicit(self):
        result = assemble_scene_exchange(manifest(), [evidence("bass_character")])
        self.assertEqual(result["exchange"]["missing_specialists"], [
            "rhythm_percussion", "tonal_harmonic", "spatial_production"
        ])

    def test_rejects_different_analysis_id(self):
        item = evidence("bass_character")
        item["analysis_id"] = "other"
        with self.assertRaises(ValueError):
            assemble_scene_exchange(manifest(), [item])

    def test_rejects_undeclared_specialist(self):
        item = evidence("rhythm_percussion")
        scene = manifest()
        del scene["specialist_versions"]["rhythm_percussion"]
        with self.assertRaises(ValueError):
            assemble_scene_exchange(scene, [item])


if __name__ == "__main__":
    unittest.main()
