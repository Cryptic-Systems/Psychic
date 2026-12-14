import unittest
from unittest.mock import MagicMock, patch

from tools.model_training.probe_fma_host import allowed_host, probe_url


class TestFmaHostDiagnostic(unittest.TestCase):
    def test_only_https_switch_hosts_are_allowed(self):
        self.assertTrue(allowed_host("https://os.unil.cloud.switch.ch/fma/fma_small.zip"))
        self.assertFalse(allowed_host("http://os.unil.cloud.switch.ch/fma/fma_small.zip"))
        self.assertFalse(allowed_host("https://example.com/fma_small.zip"))

    @patch("tools.model_training.probe_fma_host.requests.get")
    def test_range_probe_reads_at_most_one_small_chunk_and_saves_nothing(self, get):
        response = MagicMock()
        response.url = "https://os.unil.cloud.switch.ch/fma/fma_small.zip"
        response.status_code = 206
        response.headers = {"Content-Type": "application/zip", "Content-Range": "bytes 0-15/100"}
        response.history = []
        response.iter_content.return_value = iter([b"0123456789abcdef"])
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        get.return_value = response
        result = probe_url(response.url)
        self.assertEqual(result["status"], "responded")
        self.assertTrue(result["range_honored"])
        self.assertFalse(result["payload_saved"])
        self.assertEqual(result["first_bytes_read"], 16)
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["headers"]["Range"], "bytes=0-15")

    @patch("tools.model_training.probe_fma_host.requests.get")
    def test_rejects_redirect_outside_switch_host(self, get):
        response = MagicMock()
        response.url = "https://example.com/file"
        response.status_code = 200
        response.headers = {}
        response.history = [MagicMock()]
        response.__enter__.return_value = response
        response.__exit__.return_value = False
        get.return_value = response
        result = probe_url("https://os.unil.cloud.switch.ch/fma/fma_small.zip")
        self.assertEqual(result["status"], "rejected_redirect")
        self.assertFalse(result["redirect_hosts_allowed"])


if __name__ == "__main__":
    unittest.main()
