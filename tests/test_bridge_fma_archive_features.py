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
    def test_quarantines_missing_track_level_license_url_and_continues(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            base={"dataset":"atoof/fma-music-descriptions","schema_version":1,"records":[]}
            def archive_row(track_id):
                return {"track_id":track_id,"artist":"Artist","title":f"Track {track_id}",
                        "license":"CC0-1.0","license_source":"FMA track.license title",
                        "member":f"fma_large/000/{int(track_id):06d}.mp3",
                        "audio_sha256":("a" if track_id=="1" else "b")*64,"features":[0.5]*19}
            archive={"dataset":"FMA","schema_version":1,"records":[archive_row("1"),archive_row("2")]}
            candidates={"candidates":[
                {"track_id":"1","source_dataset":"FMA","license":"CC0-1.0",
                 "artist":"Artist","title":"Track 1","track_url":"http://not-https.example/license"},
                {"track_id":"2","source_dataset":"FMA","license":"CC0-1.0",
                 "artist":"Artist","title":"Track 2","track_url":"https://freemusicarchive.org/music/Artist/Track-2/"},
            ]}
            for name,obj in (("base.json",base),("archive.json",archive),("candidates.json",candidates)):
                (root/name).write_text(json.dumps(obj))
            report=bridge(root/"base.json",root/"archive.json",root/"candidates.json",
                          root/"out.json",root/"metadata.jsonl",root/"report.json")
            out=json.loads((root/"out.json").read_text())
            rows=[json.loads(line) for line in (root/"metadata.jsonl").read_text().splitlines() if line]
            self.assertEqual([row["track_id"] for row in out["records"]],["2"])
            self.assertEqual([row["track_id"] for row in rows],["2"])
            self.assertEqual(report["quarantined_records"],1)
            self.assertEqual(report["quarantine"][0]["track_id"],"1")
            self.assertEqual(report["archive_records_added"],1)

    def test_cc0_without_track_url_uses_checksum_pinned_catalogue_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            base={"dataset":"atoof/fma-music-descriptions","schema_version":1,"records":[]}
            archive={"dataset":"FMA","schema_version":1,"records":[{
                "track_id":"42","artist":"Artist","title":"CC0 Track","license":"CC0-1.0",
                "license_source":"FMA track.license title","member":"fma_large/000/000042.mp3",
                "audio_sha256":"c"*64,"features":[0.4]*19}]}
            candidates={"archive_sha1":"f0df49ffe5f2a6008d7dc83c6915b31835dfe733",
                "archive_url":"https://os.unil.cloud.switch.ch/fma/fma_metadata.zip",
                "candidates":[{"track_id":"42","source_dataset":"FMA","license":"CC0-1.0",
                    "artist":"Artist","title":"CC0 Track","track_url":""}]}
            for name,obj in (("base.json",base),("archive.json",archive),("candidates.json",candidates)):
                (root/name).write_text(json.dumps(obj))
            report=bridge(root/"base.json",root/"archive.json",root/"candidates.json",
                          root/"out.json",root/"metadata.jsonl",root/"report.json")
            row=json.loads((root/"metadata.jsonl").read_text())
            self.assertEqual(report["archive_records_added"],1)
            self.assertEqual(row["license"],"CC0-1.0")
            self.assertEqual(row["original_page"],"")
            self.assertEqual(row["license_source_url"],candidates["archive_url"])
            self.assertIn(candidates["archive_sha1"],row["license_source"])
            self.assertFalse(row["attribution_required"])

    def test_cc_by_without_track_url_is_quarantined(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            base={"dataset":"atoof/fma-music-descriptions","schema_version":1,"records":[]}
            archive={"dataset":"FMA","schema_version":1,"records":[{
                "track_id":"43","artist":"Artist","title":"BY Track","license":"CC-BY-4.0",
                "member":"fma_large/000/000043.mp3","audio_sha256":"d"*64,"features":[0.4]*19}]}
            candidates={"candidates":[{"track_id":"43","source_dataset":"FMA","license":"CC-BY-4.0",
                "artist":"Artist","title":"BY Track","track_url":""}]}
            for name,obj in (("base.json",base),("archive.json",archive),("candidates.json",candidates)):
                (root/name).write_text(json.dumps(obj))
            report=bridge(root/"base.json",root/"archive.json",root/"candidates.json",
                          root/"out.json",root/"metadata.jsonl",root/"report.json")
            self.assertEqual(report["archive_records_added"],0)
            self.assertEqual(report["quarantine"][0]["reason"],
                "cc_by_missing_or_invalid_fma_track_page_for_attribution")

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
