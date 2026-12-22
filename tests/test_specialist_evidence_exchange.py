import copy
import unittest

from specialists.shared.evidence_contract import SCHEMA_VERSION
from specialists.shared.evidence_exchange import assemble_exchange_packet


def evidence_record(specialist_id, name):
    return {
        "schema_version": SCHEMA_VERSION,
        "specialist_id": specialist_id,
        "specialist_version": "research-0.1",
        "analysis_id": "shared-scene-01",
        "evidence": [{
            "evidence_id": specialist_id + ":01",
            "name": specialist_id + "." + name,
            "value": 0.25,
            "unit": "ratio",
            "status": "valid",
            "time_scope": {"kind": "interval", "start_seconds": 0.0, "end_seconds": 1.0},
            "support": {"observations": 4, "coverage": 1.0},
            "provenance": {"origin": "measured"},
        }],
    }


class SpecialistEvidenceExchangeTests(unittest.TestCase):
    def test_bundles_all_four_specialists_in_stable_order(self):
        records = [
            evidence_record("spatial_production", "pan_excursion_proxy"),
            evidence_record("tonal_harmonic", "partial_flatness"),
            evidence_record("bass_character", "low_band_ratio"),
            evidence_record("rhythm_percussion", "onset_density"),
        ]
        packet = assemble_exchange_packet(records, "shared-scene-01")
        self.assertEqual(packet["participating_specialists"], [
            "bass_character", "rhythm_percussion",
            "tonal_harmonic", "spatial_production",
        ])
        self.assertEqual(packet["missing_specialists"], [])
        self.assertFalse(packet["fusion_performed"])
        self.assertEqual(len(packet["records"]), 4)

    def test_partial_participation_is_explicit(self):
        packet = assemble_exchange_packet([
            evidence_record("bass_character", "low_band_ratio"),
            evidence_record("rhythm_percussion", "onset_density"),
        ], "shared-scene-01")
        self.assertEqual(packet["missing_specialists"], [
            "tonal_harmonic", "spatial_production",
        ])

    def test_rejects_mixed_analysis_ids(self):
        record = evidence_record("bass_character", "low_band_ratio")
        record["analysis_id"] = "different-scene"
        with self.assertRaisesRegex(ValueError, "share"):
            assemble_exchange_packet([record], "shared-scene-01")

    def test_rejects_duplicate_specialist_records(self):
        records = [
            evidence_record("bass_character", "low_band_ratio"),
            evidence_record("bass_character", "another_measurement"),
        ]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            assemble_exchange_packet(records, "shared-scene-01")

    def test_rejects_invalid_evidence_before_exchange(self):
        record = evidence_record("tonal_harmonic", "partial_flatness")
        record["evidence"][0]["value"] = float("nan")
        with self.assertRaisesRegex(ValueError, "failed evidence validation"):
            assemble_exchange_packet([record], "shared-scene-01")

    def test_does_not_mutate_input_and_returns_independent_records(self):
        record = evidence_record("spatial_production", "pan_excursion_proxy")
        before = copy.deepcopy(record)
        packet = assemble_exchange_packet([record], "shared-scene-01")
        self.assertEqual(record, before)
        packet["records"][0]["evidence"][0]["value"] = 0.9
        self.assertEqual(record, before)


if __name__ == "__main__":
    unittest.main()
