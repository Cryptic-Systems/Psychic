import json
import tempfile
import unittest
from pathlib import Path

from tools.model_training.merge_shared_unlabelled_features import adapt
from tools.model_training.synthetic_bass_classifier_probe import sample_value, LABELS

class SharedAudioAdapterTests(unittest.TestCase):
    def row(self, rid, group, split="train"):
        return {"record_id":rid,"track_group_id":"track-"+rid,
          "split_group_id":group,"split":split,"features":[0.1]*19,
          "heuristic":{"label":"deep_sub_dominant","confidence":0.99},
          "provenance":{"license":"CC0-1.0","audio_sha256":"a"*64}}

    def test_adds_rows_without_creating_labels(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); base=root/"base.jsonl"; shared=root/"shared.jsonl"
            out=root/"out.jsonl"; report=root/"report.json"
            base.write_text(json.dumps(self.row("base","artist:a"))+"\n")
            shared.write_text(json.dumps(self.row("new","artist:b"))+"\n")
            summary=adapt(base,shared,out,report)
            rows=[json.loads(x) for x in out.read_text().splitlines()]
            added=rows[1]
            self.assertEqual(summary["shared_records_added"],1)
            self.assertEqual(added["targets"],{"bass_character":None})
            self.assertEqual(added["weak_sources"],{})
            self.assertEqual(added["heuristic"]["label"],"deep_sub_dominant")
            self.assertEqual(summary["silver_labels_created"],0)

    def test_rejects_split_group_leakage(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); base=root/"base.jsonl"; shared=root/"shared.jsonl"
            base.write_text(json.dumps(self.row("base","artist:a","train"))+"\n")
            shared.write_text(json.dumps(self.row("new","artist:a","test"))+"\n")
            with self.assertRaisesRegex(ValueError,"split-group leakage"):
                adapt(base,shared,root/"out.jsonl",root/"report.json")

class SyntheticRecipeTests(unittest.TestCase):
    def test_four_distinct_recipes_are_deterministic(self):
        self.assertEqual(set(LABELS),{"deep_sub_dominant","upper_bass_dominant","transient_weighted","broad_or_balanced"})
        for label in LABELS:
            a=sample_value(label,0.137,__import__("random").Random(1),2)
            b=sample_value(label,0.137,__import__("random").Random(1),2)
            self.assertEqual(a,b)
            self.assertTrue(-1.0<=a<=1.0)

if __name__=="__main__": unittest.main()
