import json, tempfile, unittest
from pathlib import Path
from tools.model_training.bridge_fma_archive_features import bridge

class BridgeTests(unittest.TestCase):
    def test_merges_only_inventory_licensed_archive_records(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            base={"dataset":"atoof/fma-music-descriptions","schema_version":1,"records":[]}
            archive={"dataset":"FMA","schema_version":1,"records":[{
                "track_id":"020086","artist":"Artist","title":"Track","license":"CC0-1.0",
                "license_source":"FMA track.license title","member":"fma_large/020/020086.mp3",
                "audio_sha256":"a"*64,"features":[0.5]*19,"heuristic":{"label":"upper_bass_dominant","confidence":0.9}}]}
            candidates={"candidates":[{"track_id":"20086","source_dataset":"FMA","license":"CC0-1.0","artist":"Artist","title":"Track","track_url":"https://freemusicarchive.org/music/Artist/Track/"}]}
            for name,obj in (("base.json",base),("archive.json",archive),("candidates.json",candidates)):
                (root/name).write_text(json.dumps(obj))
            bridge(root/"base.json",root/"archive.json",root/"candidates.json",
                   root/"out.json",root/"metadata.jsonl",root/"report.json")
            out=json.loads((root/"out.json").read_text())
            row=json.loads((root/"metadata.jsonl").read_text())
            self.assertEqual(len(out["records"]),1)
            self.assertEqual(row["license"],"CC0-1.0")
            self.assertEqual(row["license_status"],"catalogue_verified")
            self.assertFalse(row["attribution_required"])
            self.assertEqual(row["license_source_url"],"https://freemusicarchive.org/music/Artist/Track/")
            self.assertEqual(row["tags"],[])
            self.assertEqual(row["description"],"")
    def test_rejects_license_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            base={"dataset":"atoof/fma-music-descriptions","schema_version":1,"records":[]}
            archive={"dataset":"FMA","schema_version":1,"records":[{
                "track_id":"1","artist":"A","title":"T","license":"CC-BY-4.0",
                "member":"fma_large/000/000001.mp3","audio_sha256":"b"*64,"features":[0.2]*19}]}
            candidates={"candidates":[{"track_id":"1","source_dataset":"FMA","license":"CC0-1.0","artist":"A","title":"T"}]}
            for name,obj in (("b.json",base),("a.json",archive),("c.json",candidates)):
                (root/name).write_text(json.dumps(obj))
            with self.assertRaises(ValueError):
                bridge(root/"b.json",root/"a.json",root/"c.json",root/"o.json",root/"m.jsonl",root/"r.json")
if __name__=="__main__": unittest.main()
