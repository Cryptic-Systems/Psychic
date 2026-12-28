#!/usr/bin/env python3
"""Reusable, licence-gated audio corpus acquisition and private Hugging Face upload.

This layer is intentionally specialist-agnostic. It stores source audio and provenance;
specialist feature extraction and weak labelling are separate downstream stages.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from huggingface_hub import HfApi

from fetch_audio_resources import fetch_manifest


def safe_component(value: str, field: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", value):
        raise ValueError(f"{field} must contain only letters, digits, dot, underscore or hyphen")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Checksum-pinned JSON source manifest")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-gib", type=float, default=5.0)
    parser.add_argument("--dataset-repo", required=True, help="Private Hugging Face dataset repo, owner/name")
    parser.add_argument("--scope", default="shared", help="shared or a specialist identifier; shared is preferred for reusable source audio")
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()

    try:
        repo_id = args.dataset_repo.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*", repo_id):
            raise ValueError("--dataset-repo must be owner/name")
        scope = safe_component(args.scope, "scope")
        run_id = safe_component(args.run_id, "run-id")
        token = os.environ.get("HF_WRITE_TOKEN") or os.environ.get("HF_TOKEN")
        if not token:
            raise ValueError("HF_WRITE_TOKEN (or HF_TOKEN with write access) is required")

        result = fetch_manifest(args.manifest, args.output, args.max_gib)
        lock_path = Path(result["manifest"])
        audit = {
            "schema_version": 1,
            "pipeline": "psychic-reusable-audio-corpus-acquisition",
            "scope": scope,
            "run_id": run_id,
            "dataset_repo": repo_id,
            "assets": result["assets"],
            "declared_bytes": result["declared_bytes"],
            "manifest_file": "manifest.lock.jsonl",
            "label_status": "unlabelled_source_audio",
            "policy": {
                "accepted_licenses": ["CC0-1.0", "CC-BY-4.0"],
                "track_level_license_required": True,
                "checksum_required": "SHA-256",
                "human_labels_required_for_acquisition": False,
                "weak_labels_created_by_acquisition": False,
            },
        }
        (args.output / "acquisition-audit.json").write_text(
            json.dumps(audit, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

        api = HfApi(token=token)
        api.create_repo(repo_id=repo_id, repo_type="dataset", private=True, exist_ok=True)
        destination = f"corpora/{scope}/runs/{run_id}"
        remote_before = set(api.list_repo_files(repo_id=repo_id, repo_type="dataset"))
        prefix = destination + "/"
        if any(name.startswith(prefix) for name in remote_before):
            raise ValueError(f"remote run path already exists; choose a new run-id: {destination}")
        api.upload_folder(
            repo_id=repo_id,
            repo_type="dataset",
            folder_path=str(args.output),
            path_in_repo=destination,
            commit_message=f"Acquire licensed audio corpus: {scope} / {run_id}",
            allow_patterns=["audio/**", "manifest.lock.jsonl", "acquisition-audit.json", "acquisition-report.json"],
        )
        remote_after = set(api.list_repo_files(repo_id=repo_id, repo_type="dataset"))
        expected = {
            f"{destination}/manifest.lock.jsonl",
            f"{destination}/acquisition-audit.json",
            f"{destination}/acquisition-report.json",
        }
        expected.update(
            f"{destination}/audio/{path.name}"
            for path in (args.output / "audio").iterdir() if path.is_file()
        )
        missing = sorted(expected - remote_after)
        if missing:
            raise RuntimeError(f"Hugging Face upload read-back verification failed; missing {len(missing)} files: {missing[:5]}")
        print(json.dumps({
            **audit,
            "uploaded_to": f"{repo_id}/{destination}",
            "expected_files": len(expected),
            "verified_files": len(expected),
            "upload_verified": True,
        }, indent=2))
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
