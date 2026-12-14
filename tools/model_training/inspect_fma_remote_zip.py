#!/usr/bin/env python3
"""Inspect the official FMA ZIP central directory using HTTP byte ranges only.

This reads ZIP metadata (the end record and central directory), never MP3 member
payloads. It identifies the actual archive member paths for individually
licence-screened candidate IDs without downloading the 100+ GB archive.
"""
from __future__ import annotations

import argparse
import io
import json
import re
from pathlib import Path
from urllib.parse import urlparse
from zipfile import ZipFile

import requests

DEFAULT_ARCHIVE = "https://os.unil.cloud.switch.ch/fma/fma_large.zip"
USER_AGENT = "Psychic-FMA-Remote-ZIP-Index/1.0"
MAX_METADATA_RANGE_BYTES = 64 * 1024 * 1024


class RemoteRangeReader(io.RawIOBase):
    """Small seekable reader backed by strict HTTPS Range requests."""

    def __init__(self, url: str, timeout: int = 45):
        super().__init__()
        self.url = url
        self.timeout = timeout
        self.position = 0
        self.session = requests.Session()
        self.range_requests = 0
        self.bytes_read = 0
        self.size = self._discover_size()

    @staticmethod
    def _allowed(url: str) -> bool:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        return parsed.scheme == "https" and (host == "switch.ch" or host.endswith(".switch.ch"))

    def _get_range(self, start: int, end: int) -> bytes:
        if start < 0 or end < start or end >= self.size:
            raise ValueError("requested byte range is outside the remote file")
        response = self.session.get(
            self.url,
            headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity", "Range": f"bytes={start}-{end}"},
            allow_redirects=True,
            stream=True,
            timeout=(10, self.timeout),
        )
        try:
            if not self._allowed(response.url):
                raise RuntimeError("remote ZIP redirected outside the approved switch.ch host family")
            if response.status_code != 206:
                raise RuntimeError(f"remote ZIP did not honour byte range (HTTP {response.status_code})")
            expected = f"bytes {start}-{end}/"
            if not response.headers.get("Content-Range", "").startswith(expected):
                raise RuntimeError("remote ZIP returned an unexpected Content-Range")
            expected_length = end - start + 1
            data = response.raw.read(expected_length + 1)
            if len(data) != expected_length:
                raise RuntimeError("remote ZIP returned an incomplete byte range")
            self.range_requests += 1
            self.bytes_read += len(data)
            return data
        finally:
            response.close()

    def _discover_size(self) -> int:
        response = self.session.get(
            self.url,
            headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity", "Range": "bytes=0-0"},
            allow_redirects=True,
            stream=True,
            timeout=(10, self.timeout),
        )
        try:
            if not self._allowed(response.url):
                raise RuntimeError("remote ZIP redirected outside the approved switch.ch host family")
            if response.status_code != 206:
                raise RuntimeError(f"remote ZIP does not support byte ranges (HTTP {response.status_code})")
            match = re.fullmatch(r"bytes 0-0/(\d+)", response.headers.get("Content-Range", ""))
            if not match or len(response.raw.read(2)) != 1:
                raise RuntimeError("remote ZIP did not provide a valid size in Content-Range")
            self.range_requests += 1
            self.bytes_read += 1
            return int(match.group(1))
        finally:
            response.close()

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            target = offset
        elif whence == io.SEEK_CUR:
            target = self.position + offset
        elif whence == io.SEEK_END:
            target = self.size + offset
        else:
            raise ValueError("invalid whence")
        if target < 0:
            raise ValueError("negative seek position")
        self.position = min(target, self.size)
        return self.position

    def read(self, size: int = -1) -> bytes:
        if self.closed:
            raise ValueError("I/O operation on closed remote ZIP")
        if self.position >= self.size:
            return b""
        if size is None or size < 0:
            raise RuntimeError("unbounded reads are forbidden for remote ZIP inspection")
        if size > MAX_METADATA_RANGE_BYTES:
            raise RuntimeError("requested ZIP metadata range exceeds the 64 MiB safety cap")
        size = min(size, self.size - self.position)
        if size == 0:
            return b""
        start = self.position
        end = start + size - 1
        data = self._get_range(start, end)
        self.position += len(data)
        return data

    def close(self) -> None:
        if not self.closed:
            self.session.close()
        super().close()


def candidate_ids(path: Path) -> list[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    candidates = payload.get("candidates") if isinstance(payload, dict) else None
    if not isinstance(candidates, list):
        raise ValueError("candidate inventory must contain a candidates array")
    ids = []
    for row in candidates:
        value = str(row.get("track_id", "")).strip()
        if re.fullmatch(r"[0-9]{1,6}", value) and 0 < int(value) <= 999999:
            ids.append(f"{int(value):06d}")
    return sorted(set(ids))


def inspect_archive(candidate_path: Path, output_path: Path, archive_url: str = DEFAULT_ARCHIVE,
                    timeout: int = 45) -> dict:
    ids = candidate_ids(candidate_path)
    wanted = set(ids)
    reader = RemoteRangeReader(archive_url, timeout=timeout)
    try:
        with ZipFile(reader) as archive:
            members = archive.namelist()
        matches = {}
        for member in members:
            match = re.search(r"(?:^|/)([0-9]{3})/([0-9]{6})\.mp3$", member)
            if match and match.group(2) in wanted:
                matches[match.group(2)] = member
        report = {
            "source": "official FMA fma_large.zip central directory",
            "archive_url": archive_url,
            "archive_size_bytes": reader.size,
            "candidate_count": len(ids),
            "archive_member_count": len(members),
            "candidate_member_matches": len(matches),
            "candidate_member_missing": len(wanted - set(matches)),
            "sample_matches": [
                {"track_id": track_id, "member": matches[track_id]}
                for track_id in sorted(matches)[:25]
            ],
            "range_requests": reader.range_requests,
            "metadata_bytes_read": reader.bytes_read,
            "audio_member_payloads_read": 0,
            "archive_downloaded": False,
            "audio_downloaded": False,
            "interpretation": (
                "ZIP central-directory metadata was inspected using HTTPS byte ranges. "
                "No archive or MP3 member payload was downloaded. Member paths found here "
                "can be used by a later licence-gated selective extractor."
            ),
        }
    finally:
        reader.close()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive-url", default=DEFAULT_ARCHIVE)
    parser.add_argument("--timeout", type=int, default=45)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 120:
        parser.error("--timeout must be between 1 and 120 seconds")
    print(json.dumps(inspect_archive(args.candidates, args.output, args.archive_url, args.timeout), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
