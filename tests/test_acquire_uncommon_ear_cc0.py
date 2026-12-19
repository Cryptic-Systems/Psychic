import unittest
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch
import requests
from tools.model_training.acquire_uncommon_ear_cc0 import DurableCheckpoint, api_get, artist_key, checkpoint_due, safe_https_url, verified_track

class UncommonEarContractTests(unittest.TestCase):
    def track(self):
        return {
            "id":"fp-test","kind":"music","artist":"Example Artist","title":"Example",
            "duration_s":90,"source_page":"https://source.example/track",
            "page_url":"https://uncommonear.com/t/fp-test/example",
            "original_url":"https://media.example/audio.mp3","preview_url":"https://media.example/preview.mp3",
            "license":{"id":"cc0","name":"CC0 1.0","status":"verified",
                       "url":"https://creativecommons.org/publicdomain/zero/1.0/"},
            "terms":{"commercial":True,"credit":"none","share_alike":False},
        }


    def test_discovery_checkpoints_are_batched_with_forced_boundaries(self):
        self.assertFalse(checkpoint_due(1))
        self.assertFalse(checkpoint_due(9))
        self.assertTrue(checkpoint_due(10))
        self.assertTrue(checkpoint_due(1, force=True))

    def test_api_get_retries_rate_limit_with_bounded_wait(self):
        session = Mock()
        limited = Mock(status_code=429, headers={"Retry-After": "999"})
        success = Mock(status_code=200)
        success.json.return_value = {"tracks": []}
        session.get.side_effect = [limited, success]
        with patch("tools.model_training.acquire_uncommon_ear_cc0.time.sleep") as sleep, patch("tools.model_training.acquire_uncommon_ear_cc0.random.uniform", return_value=0):
            result = api_get(session, "/search", max_attempts=2, max_retry_after=12)
        self.assertEqual(result, {"tracks": []})
        self.assertEqual(sleep.call_args.args[0], 12)
        self.assertEqual(session.get.call_count, 2)

    def test_api_get_bounds_retries_for_transient_server_errors(self):
        session = Mock()
        session.get.return_value = Mock(status_code=503, headers={})
        with patch("tools.model_training.acquire_uncommon_ear_cc0.time.sleep"), patch("tools.model_training.acquire_uncommon_ear_cc0.random.uniform", return_value=0):
            with self.assertRaises(Exception):
                api_get(session, "/search", max_attempts=2)
        self.assertEqual(session.get.call_count, 2)

    def test_api_get_retries_connection_timeout_with_finite_budget(self):
        session = Mock()
        session.get.side_effect = requests.Timeout("slow")
        with patch("tools.model_training.acquire_uncommon_ear_cc0.time.sleep"), patch("tools.model_training.acquire_uncommon_ear_cc0.random.uniform", return_value=0):
            with self.assertRaises(requests.Timeout):
                api_get(session, "/search", max_attempts=3)
        self.assertEqual(session.get.call_count, 3)

    def test_checkpoint_save_uploads_durable_state(self):
        fake_api = Mock()
        fake_hub = Mock(HfApi=Mock(return_value=fake_api), hf_hub_download=Mock())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            checkpoint = DurableCheckpoint("dataset/repo", "17", Path(tmp), "token")
            state = {"selected": [{"id": "a"}], "records": [], "metadata": [],
                     "failures": [], "processed_ids": ["a"], "diagnostics": {}}
            checkpoint.save(state)
            fake_api.upload_file.assert_called_once()
            self.assertEqual(checkpoint.state["processed_ids"], ["a"])
            self.assertTrue((Path(tmp) / "checkpoint.json").is_file())

    def test_checkpoint_resume_restores_processed_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / "saved.json"
            saved.write_text('{"schema_version":1,"selected":[{"id":"a"}],"records":[],"metadata":[],"failures":[],"processed_ids":["a"],"diagnostics":{}}')
            fake_hub = Mock(HfApi=Mock(return_value=Mock()), hf_hub_download=Mock(return_value=str(saved)))
            with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
                checkpoint = DurableCheckpoint("dataset/repo", "17", Path(tmp), "token", resume=True)
            self.assertEqual(checkpoint.state["processed_ids"], ["a"])
            self.assertEqual(checkpoint.state["selected"][0]["id"], "a")

    def test_checkpoint_resume_restores_in_progress_discovery_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = Path(tmp) / "saved.json"
            payload = {
                "schema_version": 1,
                "selected": [{"id": "a"}],
                "records": [],
                "metadata": [],
                "failures": [],
                "processed_ids": [],
                "diagnostics": {"search_pages": 1, "search_results": 3},
                "discovery_cursor": "cursor-page-1",
                "pending_page": [{"id": "a"}, {"id": "b"}, {"id": "c"}],
                "pending_page_offset": 2,
                "pending_next_cursor": "cursor-page-2",
                "discovery_complete": False,
            }
            import json
            saved.write_text(json.dumps(payload))
            fake_hub = Mock(HfApi=Mock(return_value=Mock()), hf_hub_download=Mock(return_value=str(saved)))
            with patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
                checkpoint = DurableCheckpoint("dataset/repo", "18", Path(tmp), "token", resume=True)
            self.assertEqual(checkpoint.state["pending_page_offset"], 2)
            self.assertEqual(checkpoint.state["pending_page"][2]["id"], "c")
            self.assertFalse(checkpoint.state["discovery_complete"])
            self.assertEqual(checkpoint.state["discovery_cursor"], "cursor-page-1")

    def test_checkpoint_save_preserves_discovery_progress(self):
        fake_api = Mock()
        fake_hub = Mock(HfApi=Mock(return_value=fake_api), hf_hub_download=Mock())
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {"huggingface_hub": fake_hub}):
            checkpoint = DurableCheckpoint("dataset/repo", "19", Path(tmp), "token")
            state = {"selected": [], "records": [], "metadata": [], "failures": [],
                     "processed_ids": [], "diagnostics": {"search_pages": 1},
                     "discovery_cursor": "cursor-2", "pending_page": [{"id": "x"}],
                     "pending_page_offset": 1, "pending_next_cursor": "cursor-3",
                     "discovery_complete": False}
            checkpoint.save(state)
            self.assertEqual(checkpoint.state["pending_page_offset"], 1)
            self.assertEqual(checkpoint.state["pending_next_cursor"], "cursor-3")
            self.assertFalse(checkpoint.state["discovery_complete"])

    def test_artist_key_normalizes_case_and_whitespace(self):
        self.assertEqual(artist_key("  Example   ARTIST "), "example artist")

    def test_accepts_track_level_verified_cc0(self):
        self.assertEqual(verified_track(self.track()), (True, "accepted"))

    def test_rejects_listed_not_verified(self):
        row=self.track(); row["license"]["status"]="listed"
        self.assertEqual(verified_track(row), (False, "license_not_source_verified"))

    def test_rejects_non_cc0(self):
        row=self.track(); row["license"]["id"]="cc-by-4.0"
        self.assertEqual(verified_track(row), (False, "license_not_cc0"))

    def test_rejects_missing_original_audio(self):
        row=self.track(); row["original_url"]=None
        self.assertEqual(verified_track(row), (False, "missing_or_unsafe_original_audio_url"))

    def test_rejects_non_https(self):
        with self.assertRaises(ValueError):
            safe_https_url("http://media.example/audio.mp3")

    def test_rejects_localhost(self):
        with self.assertRaises(ValueError):
            safe_https_url("https://localhost/audio.mp3")

if __name__ == "__main__":
    unittest.main()
