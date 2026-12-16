import unittest
from tools.model_training.acquire_uncommon_ear_cc0 import artist_key, safe_https_url, verified_track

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
