import unittest

from tools.model_training.audit_shared_audio_corpus import lookup_sidecar, normalise, source_track_identity_matches, split_group_for
from tools.model_training.fetch_audio_resources import validate_manifest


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

    def test_repeated_source_track_is_allowed_only_for_same_metadata_and_split(self):
        previous = {
            "split_group": "artist a",
            "metadata_signature": ("artist a", "album a", "track a"),
        }
        self.assertTrue(source_track_identity_matches(previous, "artist a", "Artist A", "Album A", "Track A"))
        self.assertFalse(source_track_identity_matches(previous, "artist b", "Artist A", "Album A", "Track A"))
        self.assertFalse(source_track_identity_matches(previous, "artist a", "Artist A", "Album A", "Different Track"))

    def test_training_manifest_rejects_duplicate_source_track_id(self):
        base = {
            "track_group_id": "group-a", "url": "https://example.com/a.mp3",
            "sha256": "a" * 64, "license": "CC0-1.0", "source": "source",
            "attribution": "attribution", "bytes": 4096,
        }
        rows = [dict(base, id="record-a", source_track_id="20086"),
                dict(base, id="record-b", source_track_id="20086")]
        errors = validate_manifest(rows)
        self.assertTrue(any("duplicate source_track_id" in error for error in errors))

    def test_normalise_collapses_whitespace_and_case(self):
        self.assertEqual(normalise("  ARTIST   Name "), "artist name")


if __name__ == "__main__":
    unittest.main()
