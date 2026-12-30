#!/usr/bin/env python3
"""Fetch checksum-pinned, explicitly licensed audio resources from a JSON manifest.

The tool downloads audio only; it never invents labels or derives training features.
Only CC0 and CC-BY 4.0 assets are accepted by default. Files are kept outside Git.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import math
import re
import socket
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0"}
ALLOWED_BASS_LABELS = {
    "indeterminate", "deep_sub_dominant", "upper_bass_dominant",
    "transient_weighted", "broad_or_balanced",
}
REQUIRED = ("id", "track_group_id", "url", "sha256", "license",
            "source", "attribution")


def validate_manifest(rows: object) -> list[str]:
    errors: list[str] = []
    if not isinstance(rows, list) or not rows:
        return ["manifest must be a non-empty JSON array"]
    seen: set[str] = set()
    seen_source_track_ids: set[str] = set()
    for index, row in enumerate(rows):
        prefix = f"item {index + 1}"
        if not isinstance(row, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        for key in REQUIRED:
            if not isinstance(row.get(key), str) or not row[key].strip():
                errors.append(f"{prefix}: {key} must be a non-empty string")
        item_id = row.get("id")
        if isinstance(item_id, str):
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", item_id):
                errors.append(f"{prefix}: id contains unsafe filename characters")
            if item_id in seen:
                errors.append(f"{prefix}: duplicate id {item_id!r}")
            seen.add(item_id)
        source_track_id = row.get("source_track_id")
        if isinstance(source_track_id, str) and source_track_id.strip():
            if source_track_id in seen_source_track_ids:
                errors.append(f"{prefix}: duplicate source_track_id {source_track_id!r}; select one canonical audio record per source track")
            seen_source_track_ids.add(source_track_id)
        license_id = row.get("license")
        if isinstance(license_id, str) and license_id not in ALLOWED_LICENSES:
            errors.append(f"{prefix}: license {license_id!r} is not on the commercial-use allowlist")
        url = row.get("url")
        if isinstance(url, str):
            parsed = urllib.parse.urlparse(url)
            if parsed.scheme != "https" or not parsed.hostname:
                errors.append(f"{prefix}: url must be an HTTPS URL")
            elif parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
                errors.append(f"{prefix}: local URLs are not allowed")
        digest = row.get("sha256")
        if isinstance(digest, str) and not re.fullmatch(r"[a-fA-F0-9]{64}", digest):
            errors.append(f"{prefix}: sha256 must be 64 hexadecimal characters")
        size = row.get("bytes")
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            errors.append(f"{prefix}: bytes must be a positive integer")
        for key in ("split_group_id", "artist_id", "artist", "album_id", "album", "title", "source_track_id"):
            if key in row and (not isinstance(row[key], str) or not row[key].strip()):
                errors.append(f"{prefix}: {key} must be a non-empty string when supplied")
        for key in ("labeler", "bass_character"):
            if key in row and (not isinstance(row[key], str) or not row[key].strip()):
                errors.append(f"{prefix}: {key} must be a non-empty string when supplied")
        confidence = row.get("label_confidence")
        if confidence is not None and (
            isinstance(confidence, bool) or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence) or confidence < 0 or confidence > 1
        ):
            errors.append(f"{prefix}: label_confidence must be within [0, 1]")
        if "bass_character" in row and not row.get("labeler"):
            errors.append(f"{prefix}: human bass_character labels require labeler")
    return errors


def _validate_public_https_url(url: str) -> None:
    """Reject non-public destinations before every request and redirect."""
    try:
        parsed = urllib.parse.urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"invalid download URL: {exc}") from exc
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username
            or parsed.password or port not in (None, 443)):
        raise ValueError("download URL must be public HTTPS on port 443 without embedded credentials")
    host = parsed.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith(".localhost"):
        raise ValueError("localhost download destinations are not allowed")
    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal]
    except ValueError:
        try:
            addresses = [
                ipaddress.ip_address(result[4][0].split("%", 1)[0])
                for result in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            ]
        except (OSError, ValueError) as exc:
            raise ValueError(f"could not safely resolve download host {host}: {exc}") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise ValueError(f"download host {host} resolves to a non-public IP address")


class _PublicHttpsRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_public_https_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _download(row: dict, destination: Path, max_bytes: int) -> None:
    expected_size = row["bytes"]
    if expected_size > max_bytes:
        raise ValueError(f"{row['id']}: declared size exceeds configured per-file limit")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if destination.stat().st_size == expected_size and _sha256(destination) == row["sha256"].lower():
            return
        raise ValueError(f"{row['id']}: existing cached file does not match manifest")
    cached_file = row.get("cached_file")
    if cached_file:
        source = Path(cached_file)
        if not source.is_file():
            raise ValueError(f"{row['id']}: source adapter cache file is missing")
        if source.stat().st_size != expected_size or _sha256(source) != row["sha256"].lower():
            raise ValueError(f"{row['id']}: source adapter cache failed size/SHA-256 verification")
        temporary_copy = destination.with_suffix(destination.suffix + ".part")
        try:
            import shutil
            shutil.copyfile(source, temporary_copy)
            if temporary_copy.stat().st_size != expected_size or _sha256(temporary_copy) != row["sha256"].lower():
                raise ValueError(f"{row['id']}: copied source cache failed verification")
            temporary_copy.replace(destination)
            return
        except Exception:
            temporary_copy.unlink(missing_ok=True)
            raise
    _validate_public_https_url(row["url"])
    request = urllib.request.Request(row["url"], headers={"User-Agent": "Psychic-Audio-Dataset/1.0"})
    opener = urllib.request.build_opener(_PublicHttpsRedirectHandler())
    temporary = destination.with_suffix(destination.suffix + ".part")
    digest = hashlib.sha256()
    total = 0
    try:
        with opener.open(request, timeout=60) as response, temporary.open("wb") as output:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > expected_size or total > max_bytes:
                    raise ValueError(f"{row['id']}: download exceeded declared/configured size")
                digest.update(chunk)
                output.write(chunk)
        if total != expected_size:
            raise ValueError(f"{row['id']}: size mismatch (expected {expected_size}, got {total})")
        if digest.hexdigest() != row["sha256"].lower():
            raise ValueError(f"{row['id']}: SHA-256 mismatch")
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def derive_split_group_id(row: dict) -> tuple[str, str]:
    """Prefer explicit grouping, then artist, album, and finally track identity."""
    # A split group identical to track_group_id is only track-level isolation,
    # not a meaningful explicit grouping; prefer artist/album metadata instead.
    if row.get("split_group_id") and row["split_group_id"] != row["track_group_id"]:
        return row["split_group_id"], "explicit"
    artist = row.get("artist_id") or row.get("artist")
    if artist:
        return f"artist:{artist.strip().casefold()}", "artist"
    album = row.get("album_id") or row.get("album")
    if album:
        return f"album:{album.strip().casefold()}", "album"
    return row["track_group_id"], "track_fallback"


def fetch_manifest(manifest_path: Path, output_dir: Path, max_gib: float) -> dict:
    rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    errors = validate_manifest(rows)
    if errors:
        raise ValueError("\n".join(errors))
    max_bytes = int(max_gib * 1024**3)
    total_declared = sum(row["bytes"] for row in rows)
    if total_declared > max_bytes:
        raise ValueError(f"manifest declares {total_declared} bytes, over total limit {max_bytes}")
    lock_path = output_dir / "manifest.lock.jsonl"
    report_path = output_dir / "acquisition-report.json"
    output_dir.mkdir(parents=True, exist_ok=True)
    accepted: list[dict] = []
    rejected: list[dict] = []
    first_error: str | None = None
    grouping_counts = {"explicit": 0, "artist": 0, "album": 0, "track_fallback": 0}
    for row in rows:
        suffix = Path(urllib.parse.urlparse(row["url"]).path).suffix.lower()
        if not re.fullmatch(r"\.[a-z0-9]{1,8}", suffix):
            suffix = ".audio"
        audio_path = output_dir / "audio" / f"{row['id']}{suffix}"
        try:
            _download(row, audio_path, max_bytes)
            split_group_id, grouping_method = derive_split_group_id(row)
            grouping_counts[grouping_method] += 1
            record = {
                "id": row["id"],
                "track_group_id": row["track_group_id"],
                "split_group_id": split_group_id,
                "split_group_method": grouping_method,
                "artist_id": row.get("artist_id"),
                "artist": row.get("artist"),
                "album_id": row.get("album_id"),
                "album": row.get("album"),
                "title": row.get("title"),
                "source_track_id": row.get("source_track_id"),
                "audio_file": str(audio_path.relative_to(output_dir)),
                "bytes": row["bytes"],
                "sha256": row["sha256"].lower(),
                "license": row["license"],
                "source": row["source"],
                "attribution": row["attribution"],
                "bass_character": row.get("bass_character"),
                "labeler": row.get("labeler"),
                "label_confidence": row.get("label_confidence"),
            }
            accepted.append(record)
        except (OSError, ValueError, urllib.error.URLError) as exc:
            rejection = {
                "id": row["id"],
                "track_group_id": row["track_group_id"],
                "url_host": urllib.parse.urlparse(row["url"]).hostname,
                "expected_sha256": row["sha256"].lower(),
                "expected_bytes": row["bytes"],
                "license": row["license"],
                "source": row["source"],
                "reason": f"{type(exc).__name__}: {exc}",
            }
            rejected.append(rejection)
            first_error = first_error or f"{row['id']}: {exc}"
    lock_tmp = lock_path.with_suffix(".tmp")
    with lock_tmp.open("w", encoding="utf-8") as lock:
        for record in accepted:
            lock.write(json.dumps(record, sort_keys=True) + "\n")
    lock_tmp.replace(lock_path)
    report = {
        "schema_version": 1,
        "manifest_source": str(manifest_path),
        "requested_assets": len(rows),
        "accepted_assets": len(accepted),
        "rejected_assets": len(rejected),
        "accepted_bytes": sum(row["bytes"] for row in accepted),
        "split_grouping": grouping_counts,
        "rejections": rejected,
    }
    report_tmp = report_path.with_suffix(".tmp")
    report_tmp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    report_tmp.replace(report_path)
    if first_error:
        raise ValueError(
            f"{len(rejected)} of {len(rows)} assets rejected; see {report_path}; first failure: {first_error}"
        )
    return {
        "assets": len(accepted),
        "rejected_assets": 0,
        "declared_bytes": report["accepted_bytes"],
        "split_grouping": grouping_counts,
        "manifest": str(lock_path),
        "report": str(report_path),
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="JSON array of checksum-pinned audio resources")
    parser.add_argument("--output", type=Path, default=Path("dataset-cache"))
    parser.add_argument("--max-gib", type=float, default=10.0)
    args = parser.parse_args()
    if not math.isfinite(args.max_gib) or args.max_gib <= 0:
        parser.error("--max-gib must be finite and positive")
    try:
        print(json.dumps(fetch_manifest(args.manifest, args.output, args.max_gib), indent=2))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
