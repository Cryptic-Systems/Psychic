import importlib.util
import unittest
from pathlib import Path
from unittest.mock import Mock

MODULE = Path(__file__).resolve().parents[1] / "tools/model_training/fma_source_page_crosswalk.py"
SPEC = importlib.util.spec_from_file_location("fma_source_page_crosswalk", MODULE)
CROSSWALK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CROSSWALK)


class Response:
    status_code = 200
    url = "https://freemusicarchive.org/track/example/"
    encoding = "utf-8"
    def __init__(self, body, url=None, status=200):
        self.body = body.encode()
        self.url = url or self.url
        self.status_code = status
    def iter_content(self, chunk_size):
        yield self.body
    def close(self):
        pass


class CrosswalkTests(unittest.TestCase):
    def candidate(self):
        return {"source_row_index": 1, "record_id": "fma:example",
                "original_fma_url": "https://freemusicarchive.org/track/example/",
                "title": "Example Track", "artist": "Example Artist",
                "album": "Album", "license": "CC-BY-4.0"}

    def test_metadata_identity_and_license_match_is_still_review_only(self):
        body = """<html><head><title>Example Track by Example Artist</title>
        <link rel="canonical" href="https://freemusicarchive.org/track/example/">
        <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>
        </head><body>Example Track Example Artist CC BY 4.0</body></html>"""
        session = Mock()
        session.get.return_value = Response(body)
        result = CROSSWALK.probe(self.candidate(), session, 0)
        self.assertEqual(result["crosswalk_status"], "pilot_match_requires_review")
        self.assertEqual(result["reason"], "metadata_match_only_not_legal_clearance")

    def test_artist_mismatch_is_quarantined(self):
        session = Mock()
        session.get.return_value = Response("<title>Example Track</title><body>CC BY 4.0</body>")
        result = CROSSWALK.probe(self.candidate(), session, 0)
        self.assertEqual(result["reason"], "track_or_artist_identity_not_confirmed")

    def test_redirect_outside_fma_is_rejected(self):
        session = Mock()
        session.get.return_value = Response("", url="https://example.com/file", status=200)
        result = CROSSWALK.probe(self.candidate(), session, 0)
        self.assertEqual(result["reason"], "redirected_outside_fma_https")

    def test_pilot_limit_is_bounded_at_500(self):
        self.assertEqual(CROSSWALK.MAX_PILOT_LIMIT, 500)

    def test_round_robin_sample_spreads_artists(self):
        rows = [{"artist": "A", "n": 1}, {"artist": "A", "n": 2},
                {"artist": "B", "n": 3}, {"artist": "C", "n": 4}]
        chosen = CROSSWALK.select_sample(rows, 3)
        self.assertEqual({x["artist"] for x in chosen}, {"A", "B", "C"})


if __name__ == "__main__":
    unittest.main()
