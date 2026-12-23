import tempfile
import unittest

try:
    from .frequency_resolved_spatial_ild import measure_frequency_resolved_ild, run_probe
    from .generator import SceneConfig, render_scene
except ImportError:
    from frequency_resolved_spatial_ild import measure_frequency_resolved_ild, run_probe
    from generator import SceneConfig, render_scene


class FrequencyResolvedSpatialIldTests(unittest.TestCase):
    def test_measurement_is_finite_and_has_fixed_bands(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = f"{tmp}/scene.wav"
            render_scene(SceneConfig(seed=19, duration_s=0.5), wav)
            result = measure_frequency_resolved_ild(wav)
        self.assertEqual(set(result["band_summaries"]),
                         {"low", "low_mid", "high_mid", "high"})
        self.assertGreater(result["frame_count"], 0)
        self.assertGreaterEqual(result["frames_with_two_or_more_valid_bands_fraction"], 0.0)
        self.assertLessEqual(result["frames_with_two_or_more_valid_bands_fraction"], 1.0)
        for band in result["band_summaries"].values():
            self.assertGreaterEqual(band["valid_frame_fraction"], 0.0)
            self.assertLessEqual(band["valid_frame_fraction"], 1.0)

    def test_frequency_panned_source_is_measurable(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = f"{tmp}/frequency-panned.wav"
            render_scene(SceneConfig(seed=20, duration_s=0.5, source_count=1,
                source_pan_low_offsets=(-0.7,), source_pan_high_offsets=(0.7,)), wav)
            result = measure_frequency_resolved_ild(wav)
        self.assertIsNotNone(result["mean_band_ild_spread_db"])
        self.assertGreaterEqual(result["mean_band_ild_spread_db"], 0.0)

    def test_probe_reports_all_counterfactual_cases_without_fitting(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_probe(tmp, scenes_per_case=4)
        self.assertEqual(report["record_count"], 48)
        self.assertFalse(report["estimator_fitted"])
        self.assertFalse(report["thresholds_calibrated"])
        self.assertFalse(report["human_gold_present"])
        family = report["spectral_overlap_family"]
        self.assertEqual(family["mixture_source_recipe"], ["harmonic", "harmonic"])
        self.assertEqual(family["single_source_control_recipe"], ["harmonic"])
        self.assertEqual(family["frequency_offsets_hz"], [0.0, 30.0, 180.0, 600.0])
        self.assertEqual(report["schema_version"], 2)
        self.assertEqual(set(report["paired_movement_contrasts"]), {
            "low", "low_mid", "high_mid", "high"
        })
        for metrics in report["paired_movement_contrasts"].values():
            for result in metrics.values():
                self.assertEqual(result["paired_count"], 4)
                self.assertIsNotNone(result["median_delta_moving_minus_static"])
        self.assertEqual(set(report["groups"]), {
            "colocated_static_pair", "separated_static_pair",
            "separated_equal_movers", "one_of_two_sources_static_control",
            "one_of_two_sources_moves", "single_moving_source",
            "single_frequency_panned_source",
            "single_frequency_panned_matched_control",
            "mixture_exact_frequency_overlap", "mixture_near_frequency_overlap",
            "mixture_partial_harmonic_overlap", "mixture_spectrally_separated",
        })


if __name__ == "__main__":
    unittest.main()
