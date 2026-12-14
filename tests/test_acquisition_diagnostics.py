import unittest

from tools.model_training.acquire_fma_flamingo_silver import scan_candidates


class _Response:
    ok = True
    status_code = 200
    headers = {}

    def __init__(self, rows):
        self._rows = rows

    def json(self):
        return {"rows": [{"row": row} for row in self._rows]}


class _Session:
    def __init__(self, rows):
        self.rows = rows

    def get(self, _url, params, timeout):
        start = params["offset"]
        end = start + params["length"]
        return _Response(self.rows[start:end])


class AcquisitionDiagnosticsTests(unittest.TestCase):
    def test_reports_why_rows_are_not_eligible_without_relaxing_license_policy(self):
        rows = [
            {"track_id": "existing", "artist": "Artist",
             "attribution": "https://creativecommons.org/licenses/by/4.0/",
             "audio": [{"src": "https://example.invalid/a.mp3"}]},
            {"track_id": "nc", "artist": "Artist",
             "attribution": "https://creativecommons.org/licenses/by-nc/4.0/",
             "audio": [{"src": "https://example.invalid/b.mp3"}]},
            {"track_id": "no-audio", "artist": "Artist",
             "attribution": "https://creativecommons.org/licenses/by/4.0/",
             "audio": []},
            {"track_id": "eligible", "artist": "Other",
             "description": "deep sub-bass drone",
             "attribution": "https://creativecommons.org/licenses/by/4.0/",
             "audio": [{"src": "https://example.invalid/c.mp3"}]},
        ]
        diagnostics = {}
        candidates = scan_candidates(
            _Session(rows), {"existing"}, total_rows=len(rows),
            diagnostics=diagnostics,
        )
        self.assertEqual([row["track_id"] for row in candidates], ["eligible"])
        self.assertEqual(diagnostics["rows_seen"], 4)
        self.assertEqual(diagnostics["already_in_feature_checkpoint"], 1)
        self.assertEqual(diagnostics["license_not_allowlisted_or_missing"], 1)
        self.assertEqual(diagnostics["missing_audio_url"], 1)
        self.assertEqual(diagnostics["eligible_with_audio_and_allowlisted_license"], 1)
        self.assertEqual(diagnostics["candidate_count"], 1)


if __name__ == "__main__":
    unittest.main()
