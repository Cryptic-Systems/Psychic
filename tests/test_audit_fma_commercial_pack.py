import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "tools/model_training/audit_fma_commercial_pack.py"
SPEC = importlib.util.spec_from_file_location("audit_fma_commercial_pack", MODULE)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


def item(index, license_value="CC-BY 4.0", copyright_value="", artist="Artist A",
         album="Album A", url="https://freemusicarchive.org/track/example-track/"):
    return {"row_idx": index, "row": {
        "license": license_value, "copyright": copyright_value, "artist": artist,
        "album_title": album, "title": "Track", "url": url,
    }}


class CommercialPackAuditTests(unittest.TestCase):
    def test_only_existing_psychic_allowlist_passes(self):
        candidate, rejected = AUDIT.classify_row(item(1, "CC-BY 4.0"))
        self.assertIsNone(rejected)
        self.assertEqual(candidate["license"], "CC-BY-4.0")
        self.assertEqual(candidate["track_group_id"], "fma:example-track")
        candidate, rejected = AUDIT.classify_row(item(2, "CC0 1.0",
            url="https://freemusicarchive.org/track/zero/"))
        self.assertIsNone(rejected)
        self.assertEqual(candidate["license"], "CC0-1.0")
        candidate, rejected = AUDIT.classify_row(item(3, "CC-BY 3.0",
            url="https://freemusicarchive.org/track/old/"))
        self.assertIsNone(candidate)
        self.assertEqual(rejected["reason"], "record_license_outside_existing_psychic_allowlist")

    def test_legacy_http_music_urls_are_supported_with_path_scoped_ids(self):
        url = "http://freemusicarchive.org/music/Parsley_Flakes/Parsley_Flakes_mp3s/Lady_Love"
        track_id = AUDIT.track_id_from_url(url)
        self.assertTrue(track_id.startswith("legacy-"))
        candidate, rejected = AUDIT.classify_row(item(1, url=url))
        self.assertIsNone(rejected)
        self.assertEqual(candidate["source_track_id"], track_id)
        self.assertEqual(candidate["original_fma_url"], url)

    def test_legacy_track_identity_includes_artist_and_album_path(self):
        first = AUDIT.track_id_from_url(
            "http://freemusicarchive.org/music/Artist_A/Album_A/Same_Title")
        second = AUDIT.track_id_from_url(
            "http://freemusicarchive.org/music/Artist_B/Album_B/Same_Title")
        self.assertNotEqual(first, second)

    def test_copyright_conflicts_are_quarantined(self):
        candidate, rejected = AUDIT.classify_row(item(
            1, "CC-BY 4.0", "CC BY-NC-SA 3.0 US"))
        self.assertIsNone(candidate)
        self.assertEqual(rejected["reason"],
                         "nonempty_copyright_requires_manual_rights_reconciliation")

    def test_artist_grouping_prevents_cross_album_leakage(self):
        first, _ = AUDIT.classify_row(item(1, album="Album One"))
        second, _ = AUDIT.classify_row(item(2, album="Album Two",
            url="https://freemusicarchive.org/track/another/"))
        self.assertEqual(first["split_group_id"], second["split_group_id"])
        self.assertEqual(first["split_group_method"], "artist")

    def test_missing_artist_and_track_url_are_rejected(self):
        candidate, rejected = AUDIT.classify_row(item(
            1, artist="", url="https://freemusicarchive.org/track/no-artist/"))
        self.assertIsNone(candidate)
        self.assertEqual(rejected["reason"], "missing_artist_identity_for_leakage_control")
        candidate, rejected = AUDIT.classify_row(item(2,
            url="https://example.com/not-fma"))
        self.assertIsNone(candidate)
        self.assertEqual(rejected["reason"], "missing_or_unrecognized_original_fma_track_url")

    def test_duplicate_track_ids_are_quarantined(self):
        candidates, quarantine, counts = AUDIT.audit_rows([
            item(1), item(2, url="https://freemusicarchive.org/track/example-track/"),
        ], "a" * 40)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(len(quarantine), 1)
        self.assertEqual(counts["quarantine_reasons"]["duplicate_original_fma_track_id"], 1)


if __name__ == "__main__":
    unittest.main()
