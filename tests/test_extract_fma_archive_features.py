import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.extract_fma_archive_features import load_candidates, spread_candidates


class FMAArchiveCandidateTests(unittest.TestCase):
    def test_only_allowlisted_fma_candidates_are_selected(self):
        payload = {
            "candidate_count": 4,
            "candidates": [
                {"track_id": "20086", "artist": "A", "title": "One",
                 "license": "CC0-1.0", "license_source": "catalogue",
                 "source_dataset": "FMA"},
                {"track_id": "20087", "artist": "B", "title": "Two",
                 "license": "CC-BY-4.0", "license_source": "catalogue",
                 "source_dataset": "FMA"},
                {"track_id": "20088", "artist": "C", "title": "Three",
                 "license": "CC-BY-NC-4.0", "source_dataset": "FMA"},
                {"track_id": "bad/id", "artist": "D", "title": "Four",
                 "license": "CC0-1.0", "source_dataset": "FMA"},
            ],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "candidates.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            rows = load_candidates(path)
        self.assertEqual([row["track_id"] for row in rows], ["020086", "020087"])
        self.assertEqual(rows[0]["member"], "fma_large/020/020086.mp3")
        self.assertEqual(rows[1]["member"], "fma_large/020/020087.mp3")

    def test_spread_selection_samples_across_inventory(self):
        rows = [{"track_id": str(i)} for i in range(100)]
        selected = spread_candidates(rows, 10)
        indexes = [int(row["track_id"]) for row in selected]
        self.assertEqual(len(indexes), 10)
        self.assertEqual(len(set(indexes)), 10)
        self.assertGreater(indexes[-1] - indexes[0], 80)

    def test_spread_selection_keeps_small_inventory_intact(self):
        rows = [{"track_id": str(i)} for i in range(3)]
        self.assertEqual(spread_candidates(rows, 10), rows)

    def test_rejects_non_fma_source_even_if_license_is_allowed(self):
        payload = {"candidates": [
            {"track_id": "123", "license": "CC0-1.0",
             "source_dataset": "some-other-dataset"}
        ]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "candidates.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(load_candidates(path), [])


if __name__ == "__main__":
    unittest.main()
