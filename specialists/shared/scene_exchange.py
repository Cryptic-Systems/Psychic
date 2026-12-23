"""Scene-aware coordinator joining validated specialist evidence to one waveform."""
from __future__ import annotations

from collections.abc import Mapping

from specialists.shared.evidence_exchange import assemble_exchange_packet
from specialists.shared.scene_manifest import validate_scene_manifest


def assemble_scene_exchange(scene_manifest: Mapping, evidence_records) -> dict:
    """Build a no-fusion exchange packet for one explicitly identified scene.

    The manifest identifies the exact audio/split. Evidence records remain
    independently namespaced and retain their own provenance and abstentions.
    A specialist may be absent; the packet reports that absence explicitly.
    """
    validate_scene_manifest(scene_manifest)
    records = list(evidence_records) if isinstance(evidence_records, (list, tuple)) else None
    if records is None:
        raise ValueError("evidence_records must be a list or tuple")
    if not records:
        raise ValueError("at least one specialist evidence record is required")
    analysis_id = scene_manifest["analysis_id"]
    declared = set(scene_manifest["specialist_versions"])
    for record in records:
        if not isinstance(record, Mapping):
            raise ValueError("each evidence record must be a mapping")
        if record.get("analysis_id") != analysis_id:
            raise ValueError("evidence analysis_id does not match scene manifest")
        specialist = record.get("specialist_id")
        if specialist not in declared:
            raise ValueError("evidence specialist is not declared in scene manifest")
        if record.get("specialist_version") != scene_manifest["specialist_versions"][specialist]:
            raise ValueError(
                f"evidence specialist_version does not match scene manifest for {specialist}"
            )
    exchange = assemble_exchange_packet(records, analysis_id)
    return {
        "scene": {
            "scene_id": scene_manifest["scene_id"],
            "analysis_id": analysis_id,
            "audio_sha256": scene_manifest["audio_sha256"],
            "sample_rate_hz": scene_manifest["sample_rate_hz"],
            "channels": scene_manifest["channels"],
            "duration_seconds": scene_manifest["duration_seconds"],
            "split": scene_manifest["split"],
        },
        "exchange": exchange,
        "fusion_performed": False,
    }
