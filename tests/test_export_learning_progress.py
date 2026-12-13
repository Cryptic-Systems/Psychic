import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.export_learning_progress import (
    build_bundle, read_jsonl, render_report,
)


def observation(record_id="r1", label="deep_sub_dominant", model="dsp-v1"):
    return {
        "record_id": record_id,
        "track_id": "track-1",
        "observed_at": "2026-12-13T10:00:00Z",
        "model_version": model,
        "dataset_version": "dataset-v1",
        "predictions": {
            "bass_character": {
                "label": label, "confidence": 0.82, "source": "autonomous_dsp"
            },
            "genre": {
                "label": "electronic", "confidence": 0.71,
                "source": "metadata_weak_supervision"
            },
        },
        "gold_labels": [{
            "task": "bass_character", "label": "deep_sub_dominant",
            "human_reviewed": True, "reviewer_id": "reviewer-1",
        }],
        "training": {"run_id": "train-1", "status": "experimental"},
        "evaluation": {"gold_only": True, "examples": 4},
    }


class LearningProgressExportTests(unittest.TestCase):
    def test_keeps_autonomous_and_metadata_silver_sources_separate(self):
        row = observation()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.jsonl"
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            rows = read_jsonl(path)
        bundle = build_bundle(rows, json.dumps(row).encode())
        self.assertEqual(bundle["label_counts"]["silver_by_source"], {
            "autonomous_dsp": 1, "metadata_weak_supervision": 1
        })
        self.assertEqual(bundle["label_counts"]["gold_by_task_and_label"], {
            "bass_character:deep_sub_dominant": 1
        })
        self.assertTrue(bundle["policy"]["silver_is_not_evaluation_ground_truth"])
        self.assertEqual(rows[0]["predictions"]["bass_character"]["tier"], "silver")
        self.assertEqual(rows[0]["gold_labels"][0]["tier"], "gold")

    def test_compares_prediction_changes_between_exports(self):
        previous = [observation(label="deep_sub_dominant", model="dsp-v1")]
        current = [observation(label="upper_bass_dominant", model="dsp-v2")]
        bundle = build_bundle(current, b"current", previous)
        changes = bundle["prediction_changes_vs_previous_export"]
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["previous_label"], "deep_sub_dominant")
        self.assertEqual(changes[0]["current_label"], "upper_bass_dominant")
        self.assertEqual(changes[0]["current_model_version"], "dsp-v2")
        self.assertEqual(changes[0]["change_type"], "label_and_confidence_changed")

    def test_detects_confidence_only_changes(self):
        previous = [observation(label="deep_sub_dominant", model="dsp-v1")]
        current = [observation(label="deep_sub_dominant", model="dsp-v2")]
        current[0]["predictions"]["bass_character"]["confidence"] = 0.91
        bundle = build_bundle(current, b"current", previous)
        changes = bundle["prediction_changes_vs_previous_export"]
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["change_type"], "confidence_changed")
        self.assertEqual(changes[0]["previous_confidence"], 0.82)
        self.assertEqual(changes[0]["current_confidence"], 0.91)

    def test_rejects_non_gold_only_evaluation_metrics(self):
        row = observation()
        row["evaluation"]["gold_only"] = False
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.jsonl"
            path.write_text(json.dumps(row) + "\\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "gold_only"):
                read_jsonl(path)

    def test_rejects_gold_without_explicit_human_review(self):
        row = observation()
        row["gold_labels"][0]["human_reviewed"] = False
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.jsonl"
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "human_reviewed"):
                read_jsonl(path)

    def test_validates_confidence_and_emits_human_readable_report(self):
        row = observation()
        row["predictions"]["bass_character"]["confidence"] = 1.2
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observations.jsonl"
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "confidence"):
                read_jsonl(path)
        valid = observation()
        bundle = build_bundle([valid], b"valid")
        report = render_report(bundle)
        self.assertIn("Only human-reviewed gold labels", report)
        self.assertIn("Changed predictions vs previous export: 0", report)


if __name__ == "__main__":
    unittest.main()
