import unittest

from tools.model_training.build_hf_audio_manifest import source_metadata
from tools.model_training.fetch_audio_resources import derive_split_group_id


class FmaManifestMetadataTests(unittest.TestCase):
    def test_preserves_artist_and_album_and_groups_by_artist(self):
        metadata = source_metadata(
            {"artist": "  Example Artist ", "album_title": "Example Album"}
        )
        self.assertEqual(metadata["artist"], "Example Artist")
        self.assertEqual(metadata["album"], "Example Album")
        self.assertEqual(
            derive_split_group_id({
                "track_group_id": "fma:row:1",
                **metadata,
            }),
            ("artist:example artist", "artist"),
        )

    def test_uses_album_when_artist_is_missing(self):
        metadata = source_metadata({"artist": "", "album_title": "Compilation"})
        self.assertIsNone(metadata["artist"])
        self.assertEqual(metadata["album"], "Compilation")
        self.assertEqual(
            derive_split_group_id({
                "track_group_id": "fma:row:2",
                **metadata,
            }),
            ("album:compilation", "album"),
        )

    def test_falls_back_to_track_identity_only_when_catalogue_metadata_is_missing(self):
        metadata = source_metadata({})
        self.assertIsNone(metadata["artist"])
        self.assertIsNone(metadata["album"])
        self.assertEqual(
            derive_split_group_id({
                "track_group_id": "fma:row:3",
                **metadata,
            }),
            ("fma:row:3", "track_fallback"),
        )


if __name__ == "__main__":
    unittest.main()
