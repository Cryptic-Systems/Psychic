"""Tests for feature-group identifiability audit."""
import tempfile
import unittest

from .feature_group_identifiability_audit import (
    FEATURE_GROUPS, run_feature_group_identifiability_audit,
)


class FeatureGroupIdentifiabilityAuditTests(unittest.TestCase):
    def test_groups_are_disjoint_and_cover_declared_feature_families(self):
        flattened = [name for group in FEATURE_GROUPS.values() for name in group]
        self.assertEqual(len(flattened), len(set(flattened)))
        self.assertIn("ild_range_db", FEATURE_GROUPS["temporal_movement"])
        self.assertIn("interchannel_correlation", FEATURE_GROUPS["interchannel_coherence_width"])
        self.assertIn("content_spectral_centroid_hz", FEATURE_GROUPS["spectral_content"])

    def test_audit_retains_aggregates_only_and_detects_level_schema_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = run_feature_group_identifiability_audit(tmp, seed_count=4)
        self.assertEqual(report["rendered_scene_count"], 40)
        self.assertFalse(report["audio_retained"])
        self.assertFalse(report["per_scene_features_retained"])
        self.assertFalse(report["generator_settings_passed_to_extractor"])
        self.assertFalse(report["production_features_changed"])
        self.assertIn("no dedicated", report["global_level_feature_coverage"])
        self.assertEqual(set(report["interventions"]), {
            "intended_movement", "static_geometry", "stereo_width",
            "source_content", "global_level",
        })
        for intervention in report["interventions"].values():
            self.assertEqual(set(intervention["feature_effects"]), set(
                name for group in FEATURE_GROUPS.values() for name in group
            ) | {"channel_balance_db_left_over_right", "ild_mean_db",
                 "mid_side_energy_ratio_db", "interchannel_correlation",
                 "content_zero_crossing_rate", "content_crest_factor_db",
                 "content_rms_envelope_cv", "content_transient_ratio",
                 "content_spectral_flatness", "content_spectral_centroid_hz"})
