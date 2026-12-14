import csv
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.model_training.audit_fma_license_catalogue import audit_archive, normalize_license


def make_archive(path: Path) -> None:
    csv_path = path.parent / "tracks.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["", "track", "track", "artist", "track"])
        writer.writerow(["", "track", "track", "artist", "track"])
        writer.writerow(["track_id", "track_title", "track_license_url", "artist_name", "track_url"])
        writer.writerow(["1", "Eligible BY", "https://creativecommons.org/licenses/by/4.0/", "Artist A", "https://example.org/1"])
        writer.writerow(["2", "Eligible Zero", "http://creativecommons.org/publicdomain/zero/1.0/", "Artist B", "https://example.org/2"])
        writer.writerow(["3", "NC excluded", "https://creativecommons.org/licenses/by-nc/4.0/", "Artist C", "https://example.org/3"])
        writer.writerow(["4", "Missing licence", "", "Artist D", "https://example.org/4"])
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.write(csv_path, "fma_metadata/tracks.csv")


class TestFmaLicenseCatalogue(unittest.TestCase):
    def test_normalize_license_is_strict(self):
        self.assertEqual(normalize_license("https://creativecommons.org/licenses/by/4.0/"), "CC-BY-4.0")
        self.assertEqual(normalize_license("http://creativecommons.org/publicdomain/zero/1.0/"), "CC0-1.0")
        self.assertIsNone(normalize_license("https://creativecommons.org/licenses/by-nc/4.0/"))
        self.assertIsNone(normalize_license("https://creativecommons.org/licenses/by-sa/4.0/"))
        self.assertIsNone(normalize_license(""))
        self.assertIsNone(normalize_license("CC-BY-4.0"))

    def test_audit_exports_only_allowlisted_individual_licences(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            archive = tmp_path / "metadata.zip"
            report_path = tmp_path / "report.json"
            candidates_path = tmp_path / "candidates.json"
            make_archive(archive)

            report = audit_archive(archive, report_path, candidates_path, verify_checksum=False)

            self.assertEqual(report["rows_scanned"], 4)
            self.assertEqual(report["unique_track_ids"], 4)
            self.assertEqual(report["allowlisted_candidate_count"], 2)
            self.assertEqual(report["not_allowlisted_or_missing_license"], 2)
            self.assertFalse(report["audio_downloaded"])
            payload = json.loads(candidates_path.read_text(encoding="utf-8"))
            self.assertEqual([item["track_id"] for item in payload["candidates"]], ["1", "2"])
            self.assertEqual({item["license"] for item in payload["candidates"]}, {"CC-BY-4.0", "CC0-1.0"})
            self.assertTrue(all(item["audio_download_status"] == "unresolved_not_downloaded" for item in payload["candidates"]))

    def test_checksum_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "metadata.zip"
            make_archive(archive)
            with self.assertRaisesRegex(ValueError, "SHA-1 mismatch"):
                audit_archive(archive, Path(directory) / "report.json", Path(directory) / "candidates.json")


if __name__ == "__main__":
    unittest.main()
