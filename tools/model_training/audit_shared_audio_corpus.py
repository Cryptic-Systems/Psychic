#!/usr/bin/env python3
"""Audit every immutable shared-audio batch without modifying source records."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path


ALLOWED = {"CC0-1.0", "CC-BY-4.0"}
REPO = "innotrepid/psychic-audio-corpus"


def read_jsonl(path):
    rows = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            value = json.loads(line)
            if not isinstance(value, dict):
                raise ValueError(f"{path}:{n}: expected object")
            rows.append(value)
    return rows


def digest_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def normalise(value):
    return re.sub(r"\s+", " ", str(value or "").strip().casefold())


def lookup_sidecar(row, source_index, record_index, group_index):
    """Resolve additive metadata by source ID, deterministic record ID, or group ID."""
    tid = str(row.get("source_track_id") or "")
    rid = str(row.get("id") or "")
    group = str(row.get("track_group_id") or "")
    return (
        (source_index.get(tid) if tid else None)
        or (record_index.get(rid) if rid else None)
        or (group_index.get(group) if group else None)
        or {}
    )


def split_group_for(row, meta, artist, album, tid, rid):
    """Use artist, then artist+album, then source-track/record identity."""
    supplied = str(meta.get("split_group") or row.get("split_group") or "").strip()
    method = str(meta.get("split_group_method") or row.get("split_group_method") or "").strip()
    if supplied:
        if method not in {"artist", "album", "track"}:
            method = "artist" if artist else ("album" if album else "track")
        return supplied, method
    if artist:
        return normalise(artist), "artist"
    if album:
        return normalise(f"{artist or 'unknown-artist'}::{album}"), "album"
    return str(tid or rid), "track"


def source_track_identity_matches(previous, split_group, artist, album, title):
    """True only when repeated source IDs resolve to the same catalogue identity and split."""
    return (
        previous["split_group"] == split_group
        and previous["metadata_signature"] == tuple(normalise(v) for v in (artist, album, title))
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-audio", action="store_true")
    a = p.parse_args()
    token = os.environ.get("HF_TOKEN") or os.environ.get("HF_WRITE_TOKEN")
    if not token:
        raise ValueError("HF_TOKEN read secret is required")

    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi(token=token)
    files = set(api.list_repo_files(repo_id=REPO, repo_type="dataset"))
    manifests = sorted(
        x for x in files
        if x.startswith("corpora/shared/runs/") and x.endswith("/manifest.lock.jsonl")
    )
    if not manifests:
        raise ValueError("No shared corpus manifests found")

    global_ids, global_track_ids, global_hashes = {}, {}, {}
    global_split_groups = set()
    complete_metadata_ids, missing_metadata_by_id = set(), {}
    license_counts, grouping_counts, batch_counts = Counter(), Counter(), {}
    issues, audio_checked, total_bytes = [], 0, 0
    duplicate_copy_records = 0
    duplicate_source_track_records = 0
    records_total = 0

    for manifest_name in manifests:
        prefix = manifest_name.rsplit("/", 1)[0]
        run_id = prefix.rsplit("/", 1)[-1]
        local_manifest = hf_hub_download(
            repo_id=REPO, repo_type="dataset", filename=manifest_name, token=token
        )
        rows = read_jsonl(local_manifest)
        sidecar_name = prefix + "/metadata.sidecar.jsonl"
        sidecar_by_source, sidecar_by_record, sidecar_by_group = {}, {}, {}
        if sidecar_name in files:
            local_sidecar = hf_hub_download(
                repo_id=REPO, repo_type="dataset", filename=sidecar_name, token=token
            )
            for item in read_jsonl(local_sidecar):
                source_key = str(item.get("source_track_id") or "")
                record_key = str(item.get("manifest_record_id") or "")
                group_key = str(item.get("track_group_id") or item.get("source_identity") or "")
                if not any((source_key, record_key, group_key)):
                    issues.append(f"{run_id}: sidecar record has no usable manifest/source identity")
                    continue
                for index, key, label in (
                    (sidecar_by_source, source_key, "source_track_id"),
                    (sidecar_by_record, record_key, "manifest_record_id"),
                    (sidecar_by_group, group_key, "track_group_id"),
                ):
                    if key:
                        if key in index:
                            issues.append(f"{run_id}: duplicate sidecar {label} {key}")
                        index[key] = item

        batch_counts[run_id] = len(rows)
        records_total += len(rows)
        for row in rows:
            rid = str(row.get("id") or "")
            tid = str(row.get("source_track_id") or "")
            sha = str(row.get("sha256") or "").lower()
            meta = lookup_sidecar(row, sidecar_by_source, sidecar_by_record, sidecar_by_group)
            tid = tid or str(meta.get("source_track_id") or "")
            artist = row.get("artist") or meta.get("artist")
            album = row.get("album") or meta.get("album")
            title = row.get("title") or meta.get("title")
            license_id = row.get("license")
            license_counts[str(license_id)] += 1

            if not rid or not row.get("track_group_id"):
                issues.append(f"{run_id}: missing record id or track_group_id")
            signature = (str(row.get("track_group_id") or ""), sha, row.get("bytes"), license_id)
            if rid in global_ids:
                previous = global_ids[rid]
                if previous["signature"] == signature:
                    duplicate_copy_records += 1
                else:
                    issues.append(f"record id collision {rid}: {previous['run_id']} and {run_id} have different content/provenance")
            else:
                global_ids[rid] = {"run_id": run_id, "signature": signature}

            split_group, method = split_group_for(row, meta, artist, album, tid, rid)
            if not split_group:
                issues.append(f"{run_id}/{rid}: unable to derive split group")
            else:
                global_split_groups.add(split_group)
            grouping_counts[method] += 1

            if tid:
                if tid in global_track_ids:
                    previous = global_track_ids[tid]
                    if previous["record_id"] != rid:
                        if source_track_identity_matches(previous, split_group, artist, album, title):
                            # Same catalogue track acquired into more than one immutable batch.
                            # Keep both source copies intact, but count one logical track.
                            duplicate_source_track_records += 1
                        else:
                            issues.append(
                                f"conflicting duplicate source_track_id {tid}: "
                                f"{previous['run_id']}/{previous['record_id']} and {run_id}/{rid} "
                                "have different metadata or split-group identity"
                            )
                else:
                    global_track_ids[tid] = {
                        "run_id": run_id,
                        "record_id": rid,
                        "split_group": split_group,
                        "metadata_signature": tuple(normalise(v) for v in (artist, album, title)),
                    }

            if sha:
                if sha in global_hashes:
                    previous = global_hashes[sha]
                    if previous["signature"] != signature:
                        issues.append(f"audio SHA-256 collision across distinct records {sha}: {previous['run_id']} and {run_id}")
                else:
                    global_hashes[sha] = {"run_id": run_id, "signature": signature}
            else:
                issues.append(f"{run_id}/{rid}: missing SHA-256")

            if license_id not in ALLOWED:
                issues.append(f"{run_id}/{rid}: non-allowlisted license {license_id!r}")
            if all(isinstance(v, str) and v.strip() for v in (artist, album, title)):
                complete_metadata_ids.add(rid)
                missing_metadata_by_id.pop(rid, None)
            elif rid not in complete_metadata_ids:
                missing_metadata_by_id.setdefault(rid, {
                    "run_id": run_id, "id": rid, "source_track_id": tid or None,
                    "artist": bool(artist), "album": bool(album), "title": bool(title),
                })

            audio_file = row.get("audio_file")
            remote_audio = f"{prefix}/{audio_file}" if isinstance(audio_file, str) else ""
            if not remote_audio or remote_audio not in files:
                issues.append(f"{run_id}/{rid}: audio file missing from repository listing")
                continue
            size = row.get("bytes")
            if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
                issues.append(f"{run_id}/{rid}: invalid byte count")
                continue
            total_bytes += size
            if a.verify_audio:
                local_audio = hf_hub_download(
                    repo_id=REPO, repo_type="dataset", filename=remote_audio, token=token
                )
                path = Path(local_audio)
                if path.stat().st_size != size:
                    issues.append(f"{run_id}/{rid}: audio size mismatch")
                elif digest_file(path) != sha:
                    issues.append(f"{run_id}/{rid}: audio SHA-256 mismatch")
                else:
                    audio_checked += 1

    report = {
        "schema_version": 2,
        "audit": "shared_audio_corpus_readiness",
        "source_repo": REPO,
        "batches": batch_counts,
        "batch_count": len(batch_counts),
        "records": records_total,
        "declared_audio_bytes": total_bytes,
        "license_counts": dict(sorted(license_counts.items())),
        "split_group_method_counts": dict(sorted(grouping_counts.items())),
        "unique_record_ids": len(global_ids),
        "duplicate_immutable_copies_excluded_from_unique_count": duplicate_copy_records,
        "unique_source_track_ids": len(global_track_ids),
        "duplicate_source_track_records_same_metadata_and_split": duplicate_source_track_records,
        "training_manifest_must_select_one_record_per_source_track_id": True,
        "unique_split_groups": len(global_split_groups),
        "unique_audio_sha256": len(global_hashes),
        "audio_files_verified": audio_checked,
        "audio_verification_requested": bool(a.verify_audio),
        "metadata_complete_artist_album_title": len(complete_metadata_ids),
        "metadata_incomplete_count_unique_records": len(missing_metadata_by_id),
        "metadata_incomplete_records": list(missing_metadata_by_id.values()),
        "issues": issues,
        "issue_count": len(issues),
        "training_gate": (
            "blocked" if issues or missing_metadata_by_id
            else "corpus_integrity_passed; independent label evidence and gold split audit still required"
        ),
        "source_data_modified": False,
    }
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        k: v for k, v in report.items()
        if k not in {"metadata_incomplete_records", "issues"}
    }, indent=2))
    print(f"Metadata-incomplete unique records: {len(missing_metadata_by_id)}; duplicate immutable copies: {duplicate_copy_records}; repeated source-track records with matching identity: {duplicate_source_track_records}; issues: {len(issues)}")
    if issues:
        for issue in issues[:100]:
            print("AUDIT_ISSUE:", issue)
    return 1 if issues or missing_metadata_by_id else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print("ERROR:", exc, file=sys.stderr)
        raise
