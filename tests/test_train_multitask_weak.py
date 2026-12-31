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
    def test_partial_class_coverage_is_blocked_even_when_each_seen_class_has_support(self):
        rows = [
            make_row(f"train-{i}", "train",
                     {"label": "deep_sub_dominant" if i % 2 == 0 else "transient_weighted",
                      "tier": "gold", "confidence": 1.0},
                     "Electronic", "energetic", ["synth"])
            for i in range(8)
        ]
        for split in ("validation", "test"):
            rows.append(make_row(
                f"{split}-0", split,
                {"label": "deep_sub_dominant", "tier": "gold", "confidence": 1.0},
                "Electronic", "energetic", ["synth"],
            ))
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "partial.jsonl"
            output = Path(directory) / "artifact.json"
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
            artifact = train(dataset, output, min_bass_per_class=1,
                             min_semantic_positives=25, epochs=2)
            bass = artifact["bass_character"]
            self.assertEqual(bass["status"], "blocked_insufficient_class_support")
            self.assertIsNone(bass["artifact"])
            self.assertEqual(set(bass["classes_below_minimum"]),
                             {"broad_or_balanced", "upper_bass_dominant"})
            self.assertEqual(bass["gold_training_examples_by_class"]["deep_sub_dominant"], 4)
            self.assertEqual(bass["required_classes"], [
                "broad_or_balanced", "deep_sub_dominant",
                "upper_bass_dominant", "transient_weighted",
            ])

    def test_unconfirmed_silver_does_not_enter_training_without_consensus(self):
        rows = [
            make_row("gold-deep", "train",
                     {"label": "deep_sub_dominant", "tier": "gold", "confidence": 1.0},
                     "Electronic", "energetic", ["synth"]),
            make_row("gold-transient", "train",
                     {"label": "transient_weighted", "tier": "gold", "confidence": 1.0},
                     "Rock", "calm", ["guitar"]),
            make_row("silver-upper", "train",
                     {"label": "upper_bass_dominant", "tier": "silver", "confidence": 1.0},
                     "Rock", "calm", ["guitar"]),
        ]
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "pilot.jsonl"
            output = Path(directory) / "artifact.json"
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
            artifact = train(dataset, output, min_bass_per_class=1,
                             min_semantic_positives=25, epochs=2)
            bass = artifact["bass_character"]
            self.assertEqual(bass["status"], "blocked_insufficient_class_support")
            self.assertEqual(bass["classes_below_minimum"]["upper_bass_dominant"], 0)
            self.assertEqual(bass["classes_below_minimum"]["broad_or_balanced"], 0)
            self.assertEqual(bass["training_examples_by_class"].get("upper_bass_dominant", 0), 0)

    def test_silver_weighting_does_not_bypass_required_gold_classes(self):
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
            {**make_row("silver-dsp", "train",
                        {"label": "upper_bass_dominant", "tier": "silver", "confidence": 0.8,
                         "source": "autonomous_dsp_heuristic"},
                        "Rock", "calm", ["guitar"]),
             "heuristic": {"label": "upper_bass_dominant", "confidence": 0.82}},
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
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
            artifact = train(
                dataset, output, min_semantic_positives=100, epochs=5,
                silver_weight=0.35, heuristic_silver_weight=0.15,
            )
            bass = artifact["bass_character"]
            self.assertEqual(bass["status"], "blocked_insufficient_class_support")
            self.assertIsNone(bass["artifact"])
            self.assertEqual(bass["classes_below_minimum"]["broad_or_balanced"], 0)
            self.assertEqual(bass["classes_below_minimum"]["transient_weighted"], 0)
            self.assertEqual(bass["training_examples_by_class"]["deep_sub_dominant"], 2)
            self.assertEqual(bass["training_examples_by_class"]["upper_bass_dominant"], 2)
            self.assertEqual(bass["weak_label_examples_by_source"], {
                "autonomous_dsp_heuristic": 1,
                "explicit_metadata_rule": 1,
            })

    def test_all_four_classes_require_five_gold_training_examples(self):
        rows = []
        labels = ("broad_or_balanced", "deep_sub_dominant",
                  "upper_bass_dominant", "transient_weighted")
        for label in labels:
            for i in range(5):
                rows.append(make_row(
                    f"train-{label}-{i}", "train",
                    {"label": label, "tier": "gold", "confidence": 1.0},
                    "Electronic", "energetic", ["synth"],
                ))
        for split in ("validation", "test"):
            for label in labels:
                rows.append(make_row(
                    f"{split}-{label}", split,
                    {"label": label, "tier": "gold", "confidence": 1.0},
                    "Electronic", "energetic", ["synth"],
                ))
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "balanced.jsonl"
            output = Path(directory) / "artifact.json"
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
            artifact = train(dataset, output, min_semantic_positives=25, epochs=2)
            bass = artifact["bass_character"]
            self.assertEqual(bass["status"], "trained_experimental")
            self.assertEqual(bass["gold_training_examples_by_class"],
                             {label: 5 for label in labels})
            self.assertEqual(bass["artifact"]["labels"], [
                "broad_or_balanced", "deep_sub_dominant",
                "upper_bass_dominant", "transient_weighted",
            ])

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


    def test_schema_v2_weak_training_emits_23_feature_weights(self):
        rows = []
        labels = ("broad_or_balanced", "deep_sub_dominant",
                  "upper_bass_dominant", "transient_weighted")
        for split, repetitions in (("train", 5), ("validation", 1), ("test", 1)):
            for label in labels:
                for i in range(repetitions):
                    row = make_row(
                        f"{split}-{label}-{i}", split,
                        {"label": label, "tier": "gold", "confidence": 1.0},
                        "Electronic", "energetic", ["synth"],
                    )
                    row["feature_schema_version"] = 2
                    row["features"] = [0.2] * 19 + [0.7] * 4
                    rows.append(row)
        with tempfile.TemporaryDirectory() as directory:
            dataset = Path(directory) / "schema-v2.jsonl"
            output = Path(directory) / "schema-v2-model.json"
            dataset.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                               encoding="utf-8")
            artifact = train(dataset, output, min_semantic_positives=25, epochs=2)
            self.assertEqual(artifact["feature_schema_version"], 2)
            self.assertEqual(artifact["feature_count"], 23)
            self.assertEqual(len(artifact["bass_character"]["artifact"]["weights"][0]), 23)


if __name__ == "__main__":
    unittest.main()
