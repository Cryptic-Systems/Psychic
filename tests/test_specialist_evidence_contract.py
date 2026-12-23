import copy
import unittest

from specialists.shared.evidence_contract import SCHEMA_VERSION, validate_evidence_record


def record():
    return {
        "schema_version": SCHEMA_VERSION,
        "specialist_id": "spatial_production",
        "specialist_version": "research-0.1",
        "analysis_id": "scene-0001",
        "evidence": [{
            "evidence_id": "ev-0001",
            "name": "spatial_production.pan_excursion_proxy",
            "value": 0.18,
            "unit": "normalized_pan",
            "status": "valid",
            "time_scope": {"kind": "interval", "start_seconds": 0.0, "end_seconds": 1.0},
            "support": {"observations": 8, "coverage": 0.75},
            "provenance": {"origin": "dsp_proxy", "reference": "measurement-schema-0.4.0"},
            "confidence": {"value": 0.4, "semantics": "heuristic"},
        }],
    }


class SpecialistEvidenceContractTests(unittest.TestCase):
    def test_accepts_frame_local_tonal_and_track_level_bass_evidence(self):
        tonal = record()
        tonal["specialist_id"] = "tonal_harmonic"
        tonal["evidence"][0].update({
            "name": "tonal_harmonic.partial_spectral_flatness",
            "time_scope": {"kind": "frame", "frame_index": 3, "start_seconds": 0.1, "end_seconds": 0.2},
            "provenance": {"origin": "measured"},
        })
        validate_evidence_record(tonal)

        bass = record()
        bass["specialist_id"] = "bass_character"
        bass["evidence"][0].update({
            "name": "bass_character.deep_band_prominence",
            "time_scope": {"kind": "track"},
            "provenance": {"origin": "derived"},
        })
        validate_evidence_record(bass)

    def test_rejects_cross_specialist_namespace(self):
        item = record()
        item["evidence"][0]["name"] = "tonal_harmonic.partial_spectral_flatness"
        with self.assertRaisesRegex(ValueError, "namespaced"):
            validate_evidence_record(item)

    def test_rejects_non_finite_values(self):
        item = record()
        item["evidence"][0]["value"] = float("nan")
        with self.assertRaisesRegex(ValueError, "finite"):
            validate_evidence_record(item)

    def test_invalid_evidence_must_abstain_with_null_value(self):
        item = record()
        item["evidence"][0]["status"] = "insufficient_support"
        with self.assertRaisesRegex(ValueError, "must be null"):
            validate_evidence_record(item)
        item["evidence"][0]["value"] = None
        item["evidence"][0]["support"] = {"observations": 0, "coverage": 0.0}
        validate_evidence_record(item)

    def test_calibrated_confidence_requires_audit_reference(self):
        item = record()
        item["evidence"][0]["confidence"] = {"value": 0.8, "semantics": "calibrated"}
        with self.assertRaisesRegex(ValueError, "calibration_reference"):
            validate_evidence_record(item)

    def test_synthetic_truth_and_proxy_are_not_implicitly_human_gold(self):
        item = record()
        item["evidence"][0]["provenance"] = {
            "origin": "synthetic_construction", "reference": "generator-scene-truth-v1"
        }
        validate_evidence_record(item)
        self.assertNotEqual(item["evidence"][0]["provenance"]["origin"], "human_gold")

    def test_rejects_integer_values_outside_finite_float_range(self):
        item = record()
        item["evidence"][0]["value"] = 10 ** 10000
        with self.assertRaisesRegex(ValueError, "finite"):
            validate_evidence_record(item)

    def test_does_not_mutate_caller_data(self):
        item = record()
        before = copy.deepcopy(item)
        validate_evidence_record(item)
        self.assertEqual(item, before)


    def test_malformed_enum_types_raise_value_error_not_type_error(self):
        mutations = [
            (("specialist_id",), []),
            (("evidence", 0, "status"), []),
            (("evidence", 0, "time_scope", "kind"), []),
            (("evidence", 0, "provenance", "origin"), []),
            (("evidence", 0, "confidence", "semantics"), []),
        ]
        for path, value in mutations:
            with self.subTest(path=path):
                item = record()
                target = item
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    validate_evidence_record(item)

    def test_frame_index_rejects_boolean(self):
        item = record()
        item["evidence"][0]["time_scope"] = {
            "kind": "frame", "frame_index": True,
            "start_seconds": 0.0, "end_seconds": 0.1,
        }
        with self.assertRaisesRegex(ValueError, "frame_index"):
            validate_evidence_record(item)


if __name__ == "__main__":
    unittest.main()
