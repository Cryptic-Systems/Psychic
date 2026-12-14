import unittest
from unittest.mock import MagicMock, patch

from tools.model_training.audit_fma_audio_availability import audio_url, looks_like_mp3, probe


class TestFmaAudioAvailability(unittest.TestCase):
    def test_audio_url_uses_official_sharded_track_path(self):
        self.assertEqual(
            audio_url("20086"),
            "https://os.unil.cloud.switch.ch/fma/fma_large/020/020086.mp3",
        )

    def test_rejects_invalid_track_ids(self):
        for value in ("0", "-1", "1000000", "../1", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    audio_url(value)

    def test_mp3_header_detection(self):
        self.assertTrue(looks_like_mp3(b"ID3\\x04\\x00\\x00"))
        self.assertTrue(looks_like_mp3(bytes((0xFF, 0xFB, 0x90, 0x64))))
        self.assertFalse(looks_like_mp3(b"<html>"))

    @patch("tools.model_training.audit_fma_audio_availability.requests.get")
    def test_probe_reads_only_mp3_header_and_never_saves_audio(self, get):
        response = MagicMock()
        response.url = "https://os.unil.cloud.switch.ch/fma/fma_large/020/020086.mp3"
        response.status_code = 206
        response.headers = {"Content-Type": "audio/mpeg", "Content-Length": "120000"}
        response.iter_content.return_value = iter([b"ID3\\x04\\x00\\x00"])
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        get.return_value = response
        result = probe({"track_id": "20086", "license": "CC0-1.0"})
        self.assertEqual(result["status"], "available_mp3")
        self.assertFalse(result["audio_downloaded"])
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["headers"]["Range"], "bytes=0-15")

    @patch("tools.model_training.audit_fma_audio_availability.requests.get")
    def test_probe_fails_closed_on_non_mp3_response(self, get):
        response = MagicMock()
        response.url = "https://os.unil.cloud.switch.ch/not-a-track"
        response.status_code = 200
        response.headers = {"Content-Type": "text/html"}
        response.iter_content.return_value = iter([b"<html>"])
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        get.return_value = response
        result = probe({"track_id": "20086", "license": "CC0-1.0"})
        self.assertEqual(result["status"], "not_mp3_or_empty")

    @patch("tools.model_training.audit_fma_audio_availability.requests.get")
    def test_rejects_unallowlisted_licence_without_network_call(self, get):
        result = probe({"track_id": "20086", "license": "CC-BY-NC-4.0"})
        self.assertEqual(result["status"], "rejected_license")
        get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
