"""Conservative coordinator for cross-specialist evidence exchange.

This module validates and routes specialist-owned records for one analysis.
It does not fuse features, infer agreement, or turn proxies into labels.
"""
from __future__ import annotations

import copy
from typing import Any, Mapping, Sequence

from specialists.shared.evidence_contract import (
    SCHEMA_VERSION,
    SPECIALISTS,
    validate_evidence_record,
)

EXCHANGE_SCHEMA_VERSION = "1.0.0"
SPECIALIST_ORDER = (
    "bass_character",
    "rhythm_percussion",
    "tonal_harmonic",
    "spatial_production",
)


def assemble_exchange_packet(
    records: Sequence[Mapping[str, Any]],
    analysis_id: str,
) -> dict[str, Any]:
    """Validate and bundle independent evidence records for one analysis.

    Partial participation is allowed: specialists may abstain or be absent.
    Every included record remains intact and namespaced. Duplicate specialist
    records are rejected for now to avoid ambiguous replacement/merge policy.
    """
    if not isinstance(analysis_id, str) or not analysis_id.strip():
        raise ValueError("analysis_id must be a non-empty string")
    if not isinstance(records, Sequence) or isinstance(records, (str, bytes)):
        raise ValueError("records must be a sequence of evidence records")
    if not records:
        raise ValueError("at least one specialist record is required")

    copied: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, record in enumerate(records):
        try:
            validate_evidence_record(record)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"records[{index}] failed evidence validation: {exc}") from exc
        if record.get("analysis_id") != analysis_id:
            raise ValueError("all specialist records must share the requested analysis_id")
        specialist = record["specialist_id"]
        if specialist in seen:
            raise ValueError(f"duplicate specialist record: {specialist}")
        seen.add(specialist)
        copied.append(copy.deepcopy(dict(record)))

    ordered = sorted(copied, key=lambda item: SPECIALIST_ORDER.index(item["specialist_id"]))
    participating = [item["specialist_id"] for item in ordered]
    return {
        "exchange_schema_version": EXCHANGE_SCHEMA_VERSION,
        "evidence_schema_version": SCHEMA_VERSION,
        "analysis_id": analysis_id,
        "participating_specialists": participating,
        "missing_specialists": [item for item in SPECIALIST_ORDER if item not in seen],
        "records": ordered,
        "fusion_performed": False,
        "interpretation": (
            "Independent specialist evidence is bundled without feature fusion, "
            "confidence recalibration, semantic agreement claims, or label promotion."
        ),
    }
