#!/usr/bin/env python3
"""Audit every immutable shared-audio batch without modifying source records."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path
from huggingface_hub import HfApi, hf_hub_download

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

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-audio", action="store_true")
    a = p.parse_args()
    import os
    token = os.environ.get("HF_TOKEN") or os.environ.get("HF_WRITE_TOKEN")
    if not token:
        raise ValueError("HF_TOKEN read secret is required")
    api = HfApi(token=token)
    files = set(api.list_repo_files(repo_id=REPO, repo_type="dataset"))
    manifests = sorted(x for x in files if x.startswith("corpora/shared/runs/") and x.endswith("/manifest.lock.jsonl"))
    if not manifests:
        raise ValueError("No shared corpus manifests found")
    global_ids, global_groups, global_hashes = {}, {}, {}
    license_counts, grouping_counts, batch_counts = Counter(), Counter(), {}
    issues, missing_metadata, audio_checked, total_bytes = [], [], 0, 0
    records_total = 0
    for manifest_name in manifests:
        prefix = manifest_name.rsplit("/", 1)[0]
        run_id = prefix.rsplit("/", 1)[-1]
        local_manifest = hf_hub_download(repo_id=REPO, repo_type="dataset", filename=manifest_name, token=token)
        rows = read_jsonl(local_manifest)
        sidecar_name = prefix + "/metadata.sidecar.jsonl"
        sidecar = {}
        if sidecar_name in files:
            local_sidecar = hf_hub_download(repo_id=REPO, repo_type="dataset", filename=sidecar_name, token=token)
            for item in read_jsonl(local_sidecar):
                key = str(item.get("source_track_id") or "")
                if key:
                    if key in sidecar:
                        issues.append(f"{run_id}: duplicate sidecar source_track_id {key}")
                    sidecar[key] = item
        batch_counts[run_id] = len(rows)
        records_total += len(rows)
        for row in rows:
            rid = str(row.get("id") or "")
            group = str(row.get("track_group_id") or "")
            sha = str(row.get("sha256") or "").lower()
            tid = str(row.get("source_track_id") or "")
            meta = sidecar.get(tid, {})
            artist = row.get("artist") or meta.get("artist")
            album = row.get("album") or meta.get("album")
            title = row.get("title") or meta.get("title")
            license_id = row.get("license")
            license_counts[str(license_id)] += 1
            method = row.get("split_group_method") or meta.get("split_group_method") or "missing"
            grouping_counts[str(method)] += 1
            if not rid or not group:
                issues.append(f"{run_id}: missing record id or track_group_id")
            if rid in global_ids:
                issues.append(f"duplicate record id {rid}: {global_ids[rid]} and {run_id}")
            else:
                global_ids[rid] = run_id
            if group in global_groups:
                issues.append(f"duplicate track_group_id {group}: {global_groups[group]} and {run_id}")
            else:
                global_groups[group] = run_id
            if sha:
                if sha in global_hashes:
                    issues.append(f"duplicate audio SHA-256 {sha}: {global_hashes[sha]} and {run_id}")
                else:
                    global_hashes[sha] = run_id
            else:
                issues.append(f"{run_id}/{rid}: missing SHA-256")
            if license_id not in ALLOWED:
                issues.append(f"{run_id}/{rid}: non-allowlisted license {license_id!r}")
            if not all(isinstance(v, str) and v.strip() for v in (artist, album, title)):
                missing_metadata.append({"run_id": run_id, "id": rid, "source_track_id": tid or None,
                                         "artist": bool(artist), "album": bool(album), "title": bool(title)})
            if method == "missing":
                issues.append(f"{run_id}/{rid}: missing split_group_method")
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
                local_audio = hf_hub_download(repo_id=REPO, repo_type="dataset", filename=remote_audio, token=token)
                path = Path(local_audio)
                if path.stat().st_size != size:
                    issues.append(f"{run_id}/{rid}: audio size mismatch")
                elif digest_file(path) != sha:
                    issues.append(f"{run_id}/{rid}: audio SHA-256 mismatch")
                else:
                    audio_checked += 1
    report = {
        "schema_version": 1, "audit": "shared_audio_corpus_readiness",
        "source_repo": REPO, "batches": batch_counts, "batch_count": len(batch_counts),
        "records": records_total, "declared_audio_bytes": total_bytes,
        "license_counts": dict(sorted(license_counts.items())),
        "split_group_method_counts": dict(sorted(grouping_counts.items())),
        "unique_record_ids": len(global_ids), "unique_track_groups": len(global_groups),
        "unique_audio_sha256": len(global_hashes), "audio_files_verified": audio_checked,
        "audio_verification_requested": bool(a.verify_audio),
        "metadata_complete_artist_album_title": records_total - len(missing_metadata),
        "metadata_incomplete_records": missing_metadata,
        "issues": issues, "issue_count": len(issues),
        "training_gate": "blocked" if issues or missing_metadata else "corpus_integrity_passed; independent label evidence and gold split audit still required",
        "source_data_modified": False,
    }
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k != "metadata_incomplete_records" and k != "issues"}, indent=2))
    print(f"Metadata-incomplete records: {len(missing_metadata)}; issues: {len(issues)}")
    if issues:
        for issue in issues[:100]:
            print("AUDIT_ISSUE:", issue)
    return 1 if issues else 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
