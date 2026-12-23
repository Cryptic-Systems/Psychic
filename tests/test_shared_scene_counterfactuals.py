import dataclasses
import json
import os
import unittest
from pathlib import Path

from specialists.shared.counterfactual import (
    run_matched_counterfactual,
    summarize_counterfactual_matrix,
)
from specialists.spatial_production.synthetic.generator import SceneConfig


class SharedSceneCounterfactualTests(unittest.TestCase):
    def _config(self):
        return SceneConfig(
            seed=512,
            sample_rate=24000,
            duration_s=10.0,
            source_count=2,
            source_kinds=("harmonic", "percussive"),
            source_pan_offsets=(-0.25, 0.25),
            movement_extent=0.18,
            movement_cycles=1.0,
            stereo_width=0.15,
        )

    def _run_pair(self, reference, variant, changed_parameter):
        result = run_matched_counterfactual(
            reference,
            variant,
            changed_parameter,
            bass_bridge_path=os.environ.get("PSYCHIC_BASS_WAV_BRIDGE"),
            tonal_bridge_path=os.environ.get("PSYCHIC_TONAL_WAV_BRIDGE"),
        )
        self.assertEqual(result["changed_parameter"], changed_parameter)
        self.assertNotEqual(
            result["reference_audio_sha256"], result["variant_audio_sha256"]
        )
        self.assertFalse(result["fusion_performed"])
        self.assertIn("no perceptual correctness", result["interpretation"])
        expected = {
            "rhythm_percussion",
            "spatial_production",
            "bass_character",
            "tonal_harmonic",
        }
        self.assertEqual(set(result["participating_specialists"]), expected)
        self.assertEqual(set(result["specialists"]), expected)
        for specialist in result["specialists"].values():
            self.assertGreater(specialist["feature_count"], 0)
            self.assertEqual(
                specialist["feature_count"], len(specialist["features"])
            )
            for feature in specialist["features"]:
                self.assertIn("reference_status", feature)
                self.assertIn("variant_status", feature)
                if feature["delta"] is not None:
                    self.assertIsInstance(feature["delta"], (int, float))
        return result

    @unittest.skipUnless(
        all(
            os.environ.get(name) and Path(os.environ[name]).is_file()
            for name in (
                "PSYCHIC_BASS_WAV_BRIDGE",
                "PSYCHIC_TONAL_WAV_BRIDGE",
            )
        ),
        "native Bass/Tonal bridges are supplied by the dedicated CTest integration",
    )
    def test_one_factor_counterfactual_matrix_runs_all_four_specialists(self):
        results = []
        seeds = (512, 913, 2027)
        for seed in seeds:
            base = dataclasses.replace(self._config(), seed=seed)
            cases = (
                ("stereo_width", dataclasses.replace(base, stereo_width=0.35)),
                ("movement_extent", dataclasses.replace(base, movement_extent=0.32)),
                ("source_spacing_hz", dataclasses.replace(base, source_spacing_hz=260.0)),
                ("reverb_decay_s", dataclasses.replace(base, reverb_decay_s=0.45)),
                (
                    "source_level_offsets_db",
                    dataclasses.replace(base, source_level_offsets_db=(0.0, -12.0)),
                ),
            )
            for parameter, variant in cases:
                with self.subTest(seed=seed, changed_parameter=parameter):
                    results.append(self._run_pair(base, variant, parameter))

        report = summarize_counterfactual_matrix(results)
        report_path = os.environ.get("PSYCHIC_COUNTERFACTUAL_REPORT")
        if report_path:
            output = Path(report_path)
            output.parent.mkdir(parents=True, exist_ok=True)
            artifact = {
                "artifact_schema_version": "1.0.0",
                "experiment": {
                    "factors": [
                        "stereo_width",
                        "movement_extent",
                        "source_spacing_hz",
                        "reverb_decay_s",
                        "source_level_offsets_db",
                    ],
                    "seeds": list(seeds),
                    "matched_pairs": len(results),
                    "scene_renders": len(results) * 2,
                    "specialists": [
                        "bass_character",
                        "rhythm_percussion",
                        "tonal_harmonic",
                        "spatial_production",
                    ],
                    "audio_retained": False,
                    "fusion_performed": False,
                    "interpretation": (
                        "Synthetic diagnostic responses only; not perceptual "
                        "ground truth, statistical inference, or production validation."
                    ),
                },
                "summary": report,
                "comparisons": results,
            }
            output.write_text(
                json.dumps(artifact, indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            persisted = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(persisted["summary"], report)
            self.assertEqual(len(persisted["comparisons"]), len(seeds) * 5)

        self.assertEqual(report["factor_count"], 5)
        self.assertFalse(report["fusion_performed"])
        self.assertEqual(
            set(report["factors"]),
            {"stereo_width", "movement_extent", "source_spacing_hz", "reverb_decay_s", "source_level_offsets_db"},
        )
        expected_specialists = {
            "rhythm_percussion",
            "spatial_production",
            "bass_character",
            "tonal_harmonic",
        }
        for factor in report["factors"].values():
            self.assertEqual(set(factor), expected_specialists)
            for specialist in factor.values():
                self.assertEqual(specialist["replicate_count"], len(seeds))
                self.assertGreater(specialist["feature_count_per_replicate"], 0)
                self.assertGreaterEqual(specialist["valid_fraction"], 0.0)
                self.assertLessEqual(specialist["valid_fraction"], 1.0)
                self.assertGreaterEqual(specialist["status_transition_fraction"], 0.0)
                self.assertLessEqual(specialist["status_transition_fraction"], 1.0)

    def test_matrix_summary_reports_repeated_feature_deltas(self):
        with self.assertRaisesRegex(ValueError, "non-empty"):
            summarize_counterfactual_matrix([])
        def result(delta):
            return {
                "fusion_performed": False,
                "changed_parameter": "width",
                "seed": int(delta * 100),
                "specialists": {
                    "spatial_production": {
                        "feature_count": 1,
                        "valid_in_both": 1,
                        "changed_valid_values": int(delta != 0),
                        "status_transitions": 0,
                        "features": [{
                            "name": "spatial.width_proxy",
                            "delta": delta,
                            "reference_status": "valid",
                            "variant_status": "valid",
                        }],
                    }
                },
            }
        report = summarize_counterfactual_matrix(
            [result(1.0), result(2.0), result(3.0)]
        )
        feature = report["factors"]["width"]["spatial_production"]["features"][0]
        self.assertEqual(report["factors"]["width"]["spatial_production"]["replicate_seeds"], [100, 200, 300])
        self.assertEqual(feature["valid_in_both_replicates"], 3)
        self.assertEqual(feature["median_delta"], 2.0)
        self.assertEqual(feature["median_absolute_deviation"], 1.0)
        self.assertEqual(feature["median_absolute_delta"], 2.0)
        self.assertEqual(feature["max_absolute_delta"], 3.0)
        self.assertEqual(feature["zero_delta_replicates"], 0)
        self.assertEqual(feature["nonzero_direction_consistency"], 1.0)
        self.assertEqual(
            report["factors"]["width"]["spatial_production"]["replicate_count"], 3
        )
        with self.assertRaisesRegex(ValueError, "duplicate replicate seeds"):
            summarize_counterfactual_matrix([result(1.0), result(1.0)])

    def test_matrix_summary_preserves_abstention_and_support_transitions(self):
        def result(seed, reference_status, variant_status, delta):
            return {
                "fusion_performed": False,
                "changed_parameter": "low_support_probe",
                "seed": seed,
                "specialists": {
                    "spatial_production": {
                        "feature_count": 1,
                        "valid_in_both": int(reference_status == "valid" and variant_status == "valid"),
                        "changed_valid_values": int(delta is not None and delta != 0),
                        "status_transitions": int(reference_status != variant_status),
                        "features": [{
                            "name": "spatial_production.support_probe",
                            "delta": delta,
                            "reference_status": reference_status,
                            "variant_status": variant_status,
                        }],
                    }
                },
            }

        report = summarize_counterfactual_matrix([
            result(11, "valid", "valid", 0.25),
            result(12, "valid", "insufficient_support", None),
            result(13, "not_observable", "abstained", None),
        ])
        specialist = report["factors"]["low_support_probe"]["spatial_production"]
        feature = specialist["features"][0]
        self.assertEqual(feature["valid_in_both_replicates"], 1)
        self.assertEqual(feature["changed_valid_replicates"], 1)
        self.assertEqual(feature["status_transitions"], 2)
        self.assertEqual(feature["median_absolute_delta"], 0.25)
        self.assertEqual(feature["max_absolute_delta"], 0.25)
        self.assertEqual(feature["zero_delta_replicates"], 0)
        self.assertEqual(
            feature["status_transition_counts"],
            {
                "valid->insufficient_support": 1,
                "not_observable->abstained": 1,
            },
        )
        self.assertEqual(specialist["valid_fraction"], 1.0 / 3.0)
        self.assertEqual(specialist["status_transition_fraction"], 2.0 / 3.0)

        with self.assertRaisesRegex(ValueError, "non-valid matched evidence"):
            summarize_counterfactual_matrix([
                result(21, "valid", "insufficient_support", 0.1),
            ])
        with self.assertRaisesRegex(ValueError, "finite delta"):
            summarize_counterfactual_matrix([
                result(22, "valid", "valid", None),
            ])

    def test_rejects_inconsistent_specialist_aggregate_counts(self):
        malformed = {
            "fusion_performed": False,
            "changed_parameter": "aggregate_probe",
            "seed": 41,
            "specialists": {
                "spatial_production": {
                    "feature_count": 1,
                    "valid_in_both": 1,
                    "changed_valid_values": 0,
                    "status_transitions": 0,
                    "features": [{
                        "name": "spatial_production.aggregate_probe",
                        "delta": 0.5,
                        "reference_status": "valid",
                        "variant_status": "valid",
                    }],
                }
            },
        }
        with self.assertRaisesRegex(ValueError, "changed_valid_values does not match"):
            summarize_counterfactual_matrix([malformed])

    def test_rejects_unknown_evidence_status_in_matrix(self):
        malformed = {
            "fusion_performed": False,
            "changed_parameter": "status_probe",
            "seed": 31,
            "specialists": {
                "spatial_production": {
                    "feature_count": 1,
                    "valid_in_both": 0,
                    "changed_valid_values": 0,
                    "status_transitions": 1,
                    "features": [{
                        "name": "spatial_production.status_probe",
                        "delta": None,
                        "reference_status": "maybe",
                        "variant_status": "valid",
                    }],
                }
            },
        }
        with self.assertRaisesRegex(ValueError, "unknown evidence status"):
            summarize_counterfactual_matrix([malformed])

    def test_rejects_more_than_one_changed_configuration_field(self):
        reference = self._config()
        variant = dataclasses.replace(
            reference, movement_extent=0.30, stereo_width=0.25
        )
        with self.assertRaisesRegex(ValueError, "exactly the declared"):
            run_matched_counterfactual(reference, variant, "stereo_width")


if __name__ == "__main__":
    unittest.main()
