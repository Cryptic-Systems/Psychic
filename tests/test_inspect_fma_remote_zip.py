import io
import unittest
from unittest.mock import Mock, patch

from tools.model_training.inspect_fma_remote_zip import RemoteRangeReader


class RemoteRangeReaderTests(unittest.TestCase):
    @patch("tools.model_training.inspect_fma_remote_zip.requests.Session")
    def test_discovers_size_and_reads_only_requested_range(self, session_factory):
        session = Mock()
        session_factory.return_value = session

        initial = Mock()
        initial.url = "https://os.unil.cloud.switch.ch/fma/fma_large.zip"
        initial.status_code = 206
        initial.headers = {"Content-Range": "bytes 0-0/4"}
        initial.raw = Mock()
        initial.raw.read.return_value = b"a"

        ranged = Mock()
        ranged.url = initial.url
        ranged.status_code = 206
        ranged.headers = {"Content-Range": "bytes 0-1/4"}
        ranged.raw = Mock()
        ranged.raw.read.return_value = b"ab"
        session.get.side_effect = [initial, ranged]

        reader = RemoteRangeReader("https://os.unil.cloud.switch.ch/fma/fma_large.zip")
        self.assertEqual(reader.size, 4)
        self.assertEqual(reader.read(2), b"ab")
        self.assertEqual(reader.tell(), 2)
        self.assertEqual(reader.range_requests, 2)
        self.assertEqual(reader.bytes_read, 3)
        reader.close()

    @patch("tools.model_training.inspect_fma_remote_zip.requests.Session")
    def test_rejects_non_switch_redirect(self, session_factory):
        session = Mock()
        session_factory.return_value = session
        response = Mock()
        response.url = "https://example.com/file.zip"
        response.status_code = 206
        response.headers = {"Content-Range": "bytes 0-0/4"}
        response.raw = Mock()
        response.raw.read.return_value = b"a"
        session.get.return_value = response

        with self.assertRaisesRegex(RuntimeError, "outside the approved"):
            RemoteRangeReader("https://os.unil.cloud.switch.ch/fma/fma_large.zip")


if __name__ == "__main__":
    unittest.main()
