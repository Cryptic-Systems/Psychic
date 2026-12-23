"""Shared-scene identity contract for synchronized specialist evaluation.

This is metadata only: it stores no audio, file paths, renderer targets, or
perceptual labels. Construction truth belongs in a separate benchmark record.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping

_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_SPLITS = {"train", "validation", "test", "diagnostic"}


def validate_scene_manifest(record: Mapping) -> None:
    if not isinstance(record, Mapping):
        raise ValueError("scene manifest must be a mapping")
    for key in ("scene_id", "analysis_id"):
        value = record.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{key} must be a non-empty string")
    digest = record.get("audio_sha256")
    if not isinstance(digest, str) or not _SHA256.fullmatch(digest):
        raise ValueError("audio_sha256 must be a lowercase SHA-256 digest")
    rate = record.get("sample_rate_hz")
    channels = record.get("channels")
    duration = record.get("duration_seconds")
    if not isinstance(rate, int) or isinstance(rate, bool) or rate < 8000:
        raise ValueError("sample_rate_hz must be an integer >= 8000")
    if not isinstance(channels, int) or isinstance(channels, bool) or channels not in (1, 2):
        raise ValueError("channels must be 1 or 2")
    if (isinstance(duration, bool) or not isinstance(duration, (int, float))
            or not math.isfinite(duration) or duration <= 0):
        raise ValueError("duration_seconds must be positive")
    split = record.get("split")
    if not isinstance(split, str) or split not in _SPLITS:
        raise ValueError("split must be train, validation, test, or diagnostic")
    versions = record.get("specialist_versions")
    if not isinstance(versions, Mapping):
        raise ValueError("specialist_versions mapping is required")
    for specialist, version in versions.items():
        if not isinstance(specialist, str) or specialist not in {
            "bass_character", "rhythm_percussion", "tonal_harmonic", "spatial_production"
        }:
            raise ValueError(f"unknown specialist: {specialist}")
        if not isinstance(version, str) or not version.strip():
            raise ValueError(f"version for {specialist} must be non-empty")
    forbidden = {"audio_path", "audio_file", "targets", "renderer_config", "construction_truth"}
    if forbidden.intersection(record):
        raise ValueError("scene identity manifest must not contain audio paths or target/configuration data")


def assert_same_scene(records) -> None:
    """Require evidence envelopes to refer to one analysis of one exact waveform."""
    if not isinstance(records, (list, tuple)) or not records:
        raise ValueError("at least one scene record is required")
    first = records[0]
    validate_scene_manifest(first)
    identity = (
        first["scene_id"], first["analysis_id"], first["audio_sha256"],
        first["sample_rate_hz"], first["channels"], first["duration_seconds"], first["split"],
    )
    seen = set()
    for record in records:
        validate_scene_manifest(record)
        current = (
            record["scene_id"], record["analysis_id"], record["audio_sha256"],
            record["sample_rate_hz"], record["channels"], record["duration_seconds"], record["split"],
        )
        if current != identity:
            raise ValueError("specialist records do not describe the same scene/audio/split")
        for specialist in record["specialist_versions"]:
            if specialist in seen:
                raise ValueError(f"duplicate specialist analysis: {specialist}")
            seen.add(specialist)
