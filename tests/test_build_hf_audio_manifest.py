import unittest

from tools.model_training.build_hf_audio_manifest import source_metadata


class FmaManifestMetadataTests(unittest.TestCase):
    def test_preserves_artist_and_album_and_groups_by_artist(self):
        metadata = source_metadata(
            {"artist": "  Example Artist ", "album_title": "Example Album"},
            "fma:row:1",
        )
        self.assertEqual(metadata["artist"], "Example Artist")
        self.assertEqual(metadata["album"], "Example Album")
        self.assertEqual(metadata["split_group_id"], "artist:example artist")
        self.assertEqual(metadata["split_group_method"], "artist")

    def test_uses_album_when_artist_is_missing(self):
        metadata = source_metadata({"artist": "", "album_title": "Compilation"}, "fma:row:2")
        self.assertIsNone(metadata["artist"])
        self.assertEqual(metadata["album"], "Compilation")
        self.assertEqual(metadata["split_group_id"], "album:compilation")
        self.assertEqual(metadata["split_group_method"], "album")

    def test_falls_back_to_track_identity_only_when_catalogue_metadata_is_missing(self):
        metadata = source_metadata({}, "fma:row:3")
        self.assertIsNone(metadata["artist"])
        self.assertIsNone(metadata["album"])
        self.assertEqual(metadata["split_group_id"], "fma:row:3")
        self.assertEqual(metadata["split_group_method"], "track_fallback")


if __name__ == "__main__":
    unittest.main()
