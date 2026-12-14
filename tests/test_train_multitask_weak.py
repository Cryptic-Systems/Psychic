import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.train_multitask_weak import train


def make_row(record_id, split, bass, genre, mood, instruments):
    targets = {
        "bass_character": bass,
        "genre": {"labels": [genre] if genre else [], "confidence": 0.65,
                  "source": "dataset_genre_tags"},
        "mood": {"labels": [mood] if mood else [], "confidence": 0.60,
                 "source": "metadata_tags_and_description"},
        "instrumentation": {"labels": instruments, "confidence": 0.60,
                            "source": "metadata_tags_and_description"},
    }
    return {
        "record_id": record_id,
        "track_group_id": record_id,
        "split_group_id": "artist:" + record_id,
        "split": split,
        "features": [0.9 if bass and bass["label"] == "deep_sub_dominant" else 0.1] + [0.0] * 18,
        "targets": targets,
        "provenance": {"license": "CC-BY-4.0", "source": "fixture"},
    }


class WeakMultiTaskTrainerTests(unittest.TestCase):
    def test_silver_is_train_only_and_semantic_heads_are_separate(self):
        rows = []
        for i in range(6):
            label = "deep_sub_dominant" if i % 2 == 0 else "transient_weighted"
            rows.append(make_row(
                f"train-{i}", "train",
                {"label": label, "tier": "gold", "confidence": 0.95},
                "Electronic" if i % 2 == 0 else "Rock",
                "energetic" if i % 2 == 0 else "calm",
                ["synth"] if i % 2 == 0 else ["guitar"],
            ))
        rows.append(make_row(
            "train-silver", "train",
            {"label": "deep_sub_dominant", "tier": "silver", "confidence": 0.65},
            "Electronic", "energetic", ["synth"],
        ))
        for split in ("validation", "test"):
            for i, label in enumerate(("deep_sub_dominant", "transient_weighted")):
                rows.append(make_row(
                    f"{split}-{i}", split,
                    {"label": label, "tier": "gold", "confidence": 1.0},
                    "Electronic" if i == 0 else "Rock",
                    "energetic" if i == 0 else "calm",
                    ["synth"] if i == 0 else ["guitar"],
                ))

        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "silver.jsonl"
            output = Path(directory) / "artifact.json"
            dataset.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )
            artifact = train(
                dataset, output, min_bass_per_class=1,
                min_semantic_positives=2, epochs=20,
            )
            bass = artifact["bass_character"]
            self.assertEqual(bass["status"], "trained_experimental")
            self.assertEqual(bass["training_examples_by_class"]["deep_sub_dominant"], 4)
            self.assertEqual(bass["artifact"]["validation_gold_metrics"]["examples"], 2)
            self.assertEqual(bass["artifact"]["test_gold_metrics"]["examples"], 2)
            self.assertEqual(
                bass["artifact"]["fit"]["source_counts"]["silver:deep_sub_dominant"], 1
            )
            self.assertIn("Electronic", artifact["semantic_tasks"]["genre"]["heads"])
            self.assertIn("energetic", artifact["semantic_tasks"]["mood"]["heads"])
            self.assertIn("synth", artifact["semantic_tasks"]["instrumentation"]["heads"])
            self.assertIn("not_reported", artifact["semantic_tasks"]["genre"]["evaluation"])
            self.assertEqual(
                artifact["training_config"]["semantic_supervision"],
                "positive_unlabeled_with_low_weight_unlabeled_penalty",
            )
            self.assertEqual(
                artifact["training_config"]["semantic_unlabeled_negative_weight"], 0.05
            )
            self.assertTrue(output.exists())

    def test_default_policy_trains_with_confident_silver_and_gold_without_large_class_gate(self):
        rows = [
            make_row("a", "train", {"label": "deep_sub_dominant", "tier": "gold", "confidence": 0.95},
                     "Electronic", "energetic", ["synth"]),
            make_row("b", "train", {"label": "transient_weighted", "tier": "gold", "confidence": 0.95},
                     "Rock", "calm", ["guitar"]),
            make_row("c", "train", {"label": "deep_sub_dominant", "tier": "silver", "confidence": 0.80},
                     "Electronic", "energetic", ["synth"]),
            make_row("d", "train", {"label": "transient_weighted", "tier": "silver", "confidence": 0.40},
                     "Rock", "calm", ["guitar"]),
        ]
        for split in ("validation", "test"):
            for i, label in enumerate(("deep_sub_dominant", "transient_weighted")):
                rows.append(make_row(
                    f"{split}-{i}", split,
                    {"label": label, "tier": "gold", "confidence": 1.0},
                    "Electronic" if i == 0 else "Rock",
                    "energetic" if i == 0 else "calm",
                    ["synth"] if i == 0 else ["guitar"],
                ))
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "pilot.jsonl"
            output = Path(directory) / "artifact.json"
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
            artifact = train(dataset, output, min_semantic_positives=25, epochs=5)
            bass = artifact["bass_character"]
            self.assertEqual(bass["status"], "trained_experimental")
            self.assertEqual(bass["training_examples_by_class"]["deep_sub_dominant"], 2)
            self.assertEqual(bass["training_examples_by_class"]["transient_weighted"], 1)
            self.assertEqual(bass["silver_examples_excluded_below_confidence"], 1)
            self.assertEqual(bass["artifact"]["fit"]["source_counts"]["silver:deep_sub_dominant"], 1)


    def test_dsp_heuristic_silver_gets_lower_weight_than_metadata_silver(self):
        rows = [
            make_row("gold-deep", "train",
                     {"label": "deep_sub_dominant", "tier": "gold", "confidence": 1.0},
                     "Electronic", "energetic", ["synth"]),
            make_row("gold-upper", "train",
                     {"label": "upper_bass_dominant", "tier": "gold", "confidence": 1.0},
                     "Rock", "calm", ["guitar"]),
            make_row("silver-metadata", "train",
                     {"label": "deep_sub_dominant", "tier": "silver", "confidence": 0.8,
                      "source": "explicit_metadata_rule"},
                     "Electronic", "energetic", ["synth"]),
            make_row("silver-dsp", "train",
                     {"label": "upper_bass_dominant", "tier": "silver", "confidence": 0.8,
                      "source": "autonomous_dsp_heuristic"},
                     "Rock", "calm", ["guitar"]),
        ]
        for split in ("validation", "test"):
            for label in ("deep_sub_dominant", "upper_bass_dominant"):
                rows.append(make_row(
                    f"{split}-{label}", split,
                    {"label": label, "tier": "gold", "confidence": 1.0},
                    "Electronic", "energetic", ["synth"],
                ))
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "silver.jsonl"
            output = Path(directory) / "artifact.json"
            dataset.write_text("\\n".join(json.dumps(row) for row in rows) + "\\n",
                               encoding="utf-8")
            artifact = train(
                dataset, output, min_semantic_positives=100, epochs=5,
                silver_weight=0.35, heuristic_silver_weight=0.15,
            )
            fit = artifact["bass_character"]["artifact"]["fit"]
            self.assertAlmostEqual(fit["weighted_examples"], 2.4)
            self.assertEqual(
                fit["source_detail_counts"]["silver:explicit_metadata_rule:deep_sub_dominant"], 1
            )
            self.assertEqual(
                fit["source_detail_counts"]["silver:autonomous_dsp_heuristic:upper_bass_dominant"], 1
            )
            self.assertEqual(artifact["training_config"]["silver_weight"], 0.35)
            self.assertEqual(artifact["training_config"]["heuristic_silver_weight"], 0.15)

    def test_bass_training_is_blocked_when_class_support_is_too_small(self):
        rows = [
            make_row(
                f"train-{i}", "train",
                {"label": "deep_sub_dominant" if i % 2 == 0 else "transient_weighted",
                 "tier": "gold", "confidence": 1.0},
                "Electronic", "energetic", ["synth"],
            )
            for i in range(4)
        ]
        for split in ("validation", "test"):
            rows.append(make_row(
                f"{split}-0", split,
                {"label": "deep_sub_dominant", "tier": "gold", "confidence": 1.0},
                "Electronic", "energetic", ["synth"],
            ))
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "small.jsonl"
            output = Path(directory) / "artifact.json"
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
            artifact = train(dataset, output, min_bass_per_class=25,
                             min_semantic_positives=25, epochs=2)
            self.assertEqual(
                artifact["bass_character"]["status"],
                "blocked_insufficient_class_support",
            )
            self.assertIsNone(artifact["bass_character"]["artifact"])


if __name__ == "__main__":
    unittest.main()
