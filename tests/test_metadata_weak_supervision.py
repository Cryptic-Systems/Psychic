import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.metadata_weak_supervision import (
    approved_license, build, infer_bass, semantic_targets,
)


class MetadataWeakSupervisionTests(unittest.TestCase):
    def test_license_allowlist_is_exact(self):
        self.assertEqual(
            approved_license("License: https://creativecommons.org/licenses/by/4.0/"),
            "CC-BY-4.0",
        )
        self.assertEqual(
            approved_license("License: https://creativecommons.org/publicdomain/zero/1.0/"),
            "CC0-1.0",
        )
        self.assertIsNone(
            approved_license("License: https://creativecommons.org/licenses/by-nc/4.0/")
        )
        self.assertIsNone(
            approved_license("License: https://creativecommons.org/licenses/by-nd/4.0/")
        )

    def test_bass_label_requires_unambiguous_explicit_evidence(self):
        label, confidence, evidence = infer_bass("deep sub-bass drones and dark ambience")
        self.assertEqual(label, "deep_sub_dominant")
        self.assertEqual(infer_bass("deep sub‑bass drones")[0], "deep_sub_dominant")
        self.assertGreater(confidence, 0.5)
        self.assertTrue(evidence)
        self.assertIsNone(infer_bass("Electronic, cinematic, energetic")[0])
        self.assertIsNone(infer_bass("deep sub-bass and upper-bass emphasis")[0])

    def test_semantic_tasks_remain_separate(self):
        targets = semantic_targets(
            ["ominous", "bass", "metallic"],
            ["Soundtrack", "Instrumental"],
            "Sparse deep sub-bass, metallic textures and dissonant drones.",
        )
        self.assertIn("Soundtrack", targets["genre"]["labels"])
        self.assertIn("ominous", targets["mood"]["labels"])
        self.assertIn("sub-bass", targets["instrumentation"]["labels"])
        self.assertNotIn("Soundtrack", targets["mood"]["labels"])

    def test_export_preserves_gold_and_marks_silver_and_rejects_nc(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            features = {
                "records": [
                    {"track_id": "1", "features": [0.1] * 19,
                     "audio_sha256": "a" * 64, "heuristic": None},
                    {"track_id": "2", "features": [0.2] * 19,
                     "audio_sha256": "b" * 64, "heuristic": None},
                    {"track_id": "3", "features": [0.3] * 19,
                     "audio_sha256": "c" * 64, "heuristic": None},
                ]
            }
            annotations = {"annotations": [
                {"track_id": "1", "bass_character": "broad_or_balanced",
                 "label_confidence": 0.9}
            ]}
            metadata = [
                {"track_id": "1", "artist": "Artist A", "title": "One",
                 "description": "deep sub-bass drones",
                 "tags": ["ominous", "bass"], "genre_tags": ["Soundtrack"],
                 "attribution": "https://creativecommons.org/licenses/by/4.0/",
                 "original_page": "https://example.org/1"},
                {"track_id": "2", "artist": "Artist B", "title": "Two",
                 "description": "deep sub-bass drones",
                 "tags": ["dark"], "genre_tags": ["Electronic"],
                 "attribution": "https://creativecommons.org/licenses/by/4.0/",
                 "original_page": "https://example.org/2"},
                {"track_id": "3", "artist": "Artist C", "title": "Three",
                 "description": "deep sub-bass drones", "tags": [],
                 "genre_tags": ["Rock"],
                 "attribution": "https://creativecommons.org/licenses/by-nc/4.0/",
                 "original_page": "https://example.org/3"},
            ]
            (root / "features.json").write_text(json.dumps(features))
            (root / "annotations.json").write_text(json.dumps(annotations))
            (root / "metadata.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in metadata)
            )
            report = build(root / "metadata.jsonl", root / "features.json",
                           root / "annotations.json", root / "out.jsonl",
                           root / "report.json")
            rows = [json.loads(x) for x in (root / "out.jsonl").read_text().splitlines()]
            self.assertEqual(report["records_written"], 2)
            self.assertEqual(rows[0]["targets"]["bass_character"]["tier"], "gold")
            self.assertEqual(rows[0]["targets"]["bass_character"]["label"],
                             "broad_or_balanced")
            self.assertEqual(rows[1]["targets"]["bass_character"]["tier"], "silver")
            self.assertGreaterEqual(rows[1]["targets"]["bass_character"]["confidence"], 0.5)
            self.assertTrue(report["silver_labels_are_not_ground_truth"])


if __name__ == "__main__":
    unittest.main()
