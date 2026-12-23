import unittest

from specialists.spatial_production.synthetic.baseline_training import _fit_transform, _vector
from specialists.spatial_production.synthetic.feature_extraction import FEATURE_NAMES
from specialists.spatial_production.synthetic.training_support_abstention import (
    _nearest_support_distance, _risk_curve,
)


class TrainingSupportAbstentionTests(unittest.TestCase):
    def test_training_support_distance_is_zero_for_identical_vector(self):
        row = {"features": {name: 0.0 for name in FEATURE_NAMES}, "label": 0}
        transform = _fit_transform([row])
        vectors = [_vector(row, transform)]
        self.assertEqual(_nearest_support_distance(row, vectors, transform), 0.0)

    def test_support_distance_curve_uses_same_coverage_as_margin(self):
        rows = [
            {"label": 0, "score": 0.1, "margin": 0.4, "support_distance": 0.1},
            {"label": 1, "score": 0.9, "margin": 0.4, "support_distance": 0.2},
            {"label": 0, "score": 0.8, "margin": 0.3, "support_distance": 0.8},
            {"label": 1, "score": 0.2, "margin": 0.3, "support_distance": 0.9},
        ]
        margin = _risk_curve(rows, "margin", True, 0.5)
        support = _risk_curve(rows, "support_distance", False, 0.5)
        self.assertEqual(
            [row["actual_coverage"] for row in margin],
            [row["actual_coverage"] for row in support],
        )
        self.assertEqual(margin[-1]["retained_examples"], len(rows))


if __name__ == "__main__":
    unittest.main()
