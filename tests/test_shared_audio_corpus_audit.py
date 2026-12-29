import unittest

from tools.model_training.audit_shared_audio_corpus import lookup_sidecar, normalise, split_group_for


class SharedAudioCorpusSplitGroupTests(unittest.TestCase):
    def test_artist_group_is_shared_across_tracks(self):
        first = split_group_for({}, {}, "Artist A", "Album One", "101", "record-1")
        second = split_group_for({}, {}, "Artist A", "Album Two", "102", "record-2")
        self.assertEqual(first, ("artist a", "artist"))
        self.assertEqual(second, first)

    def test_sidecar_split_group_is_preserved(self):
        result = split_group_for(
            {}, {"split_group": "artist a", "split_group_method": "artist"},
            "Artist A", "Album One", "101", "record-1"
        )
        self.assertEqual(result, ("artist a", "artist"))

    def test_album_fallback_is_namespaced_by_artist(self):
        a = split_group_for({}, {}, "", "Greatest Hits", "101", "record-1")
        b = split_group_for({}, {}, "", "Greatest Hits", "102", "record-2")
        self.assertEqual(a, ("unknown-artist::greatest hits", "album"))
        self.assertEqual(b, a)

    def test_track_fallback_is_unique_to_track(self):
        a = split_group_for({}, {}, "", "", "101", "record-1")
        b = split_group_for({}, {}, "", "", "102", "record-2")
        self.assertEqual(a, ("101", "track"))
        self.assertNotEqual(a, b)

    def test_sidecar_matches_deterministic_manifest_record_id(self):
        metadata = {"artist": "Artist A", "album": "Album A", "title": "Track A"}
        row = {"id": "hf-audio-abc123", "track_group_id": "source:default:train:7"}
        self.assertEqual(
            lookup_sidecar(row, {}, {"hf-audio-abc123": metadata}, {}),
            metadata,
        )

    def test_sidecar_matches_track_group_identity(self):
        metadata = {"artist": "Artist B"}
        row = {"id": "legacy-record", "track_group_id": "source:default:train:8"}
        self.assertEqual(
            lookup_sidecar(row, {}, {}, {"source:default:train:8": metadata}),
            metadata,
        )

    def test_normalise_collapses_whitespace_and_case(self):
        self.assertEqual(normalise("  ARTIST   Name "), "artist name")


if __name__ == "__main__":
    unittest.main()
