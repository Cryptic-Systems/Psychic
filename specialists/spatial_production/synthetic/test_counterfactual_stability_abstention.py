import unittest

from specialists.spatial_production.synthetic.counterfactual_stability_abstention import (
    _ACTIVE_THRESHOLD, _risk_curve, _variant_conditions,
)


class CounterfactualStabilityAbstentionTests(unittest.TestCase):
    def test_views_preserve_motion_and_frequency_but_perturb_nuisance_factors(self):
        condition = {
            "primary_pan": -0.2, "secondary_pan": 0.3,
            "width": 0.2, "movement": 0.07,
            "frequency_offset": 170.0, "level_offset": -6.0,
        }
        variants = _variant_conditions(condition)
        self.assertEqual(len(variants), 3)
        for variant in variants:
            self.assertEqual(variant["movement"], condition["movement"])
            self.assertEqual(variant["frequency_offset"], condition["frequency_offset"])
        self.assertNotEqual(variants[0]["primary_pan"], condition["primary_pan"])
        self.assertNotEqual(variants[1]["width"], condition["width"])
        self.assertNotEqual(variants[2]["level_offset"], condition["level_offset"])
        self.assertEqual(condition["width"], 0.2)

    def test_stability_and_margin_curves_have_matched_coverages(self):
        _ACTIVE_THRESHOLD[0] = 0.5
        rows = [
            {"label": 0, "base_score": 0.1, "margin": 0.4, "instability": 0.01},
            {"label": 1, "base_score": 0.9, "margin": 0.4, "instability": 0.02},
            {"label": 0, "base_score": 0.8, "margin": 0.3, "instability": 0.4},
            {"label": 1, "base_score": 0.2, "margin": 0.3, "instability": 0.5},
        ]
        margin = _risk_curve(rows, "margin", True)
        stability = _risk_curve(rows, "instability", False)
        self.assertEqual([x["actual_coverage"] for x in margin],
                         [x["actual_coverage"] for x in stability])
        self.assertEqual([x["retained_examples"] for x in margin],
                         [x["retained_examples"] for x in stability])
        self.assertEqual(margin[-1]["retained_examples"], len(rows))


if __name__ == "__main__":
    unittest.main()
