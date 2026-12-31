#!/usr/bin/env python3
"""Bounded metadata-only FMA source-page crosswalk pilot; never fetches audio."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ALLOWED_HOSTS = {"freemusicarchive.org", "www.freemusicarchive.org"}
LICENSE_MARKERS = {
    "CC-BY-4.0": ("creativecommons.org/licenses/by/4.0", "cc by 4.0", "attribution 4.0"),
    "CC0-1.0": ("creativecommons.org/publicdomain/zero/1.0", "cc0 1.0", "cc0"),
}
MAX_BODY = 1_000_000
MAX_PILOT_LIMIT = 500


def norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", html.unescape(value or "").casefold()).strip()


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = False
        self.title_text = []
        self.text = []
        self.meta = []
        self.links = []
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "title":
            self.title = True
        if tag.lower() == "meta":
            self.meta.append({"name": attrs.get("name") or attrs.get("property") or "",
                              "content": attrs.get("content") or ""})
        if tag.lower() == "link":
            rel, href = (attrs.get("rel") or "").casefold(), attrs.get("href")
            if href and "canonical" in rel:
                self.canonical = href
            if href and ("license" in rel or "licence" in rel):
                self.links.append({"href": href, "text": ""})
        if tag.lower() == "a" and attrs.get("href"):
            self.links.append({"href": attrs["href"], "text": ""})

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.title = False

    def handle_data(self, data):
        if self.title:
            self.title_text.append(data)
        if data.strip():
            self.text.append(data)
        if self.links:
            # Anchor text is only an auxiliary evidence field.
            self.links[-1]["text"] += data


def select_sample(rows, limit):
    """Deterministic round-robin over artist groups to avoid a single-artist pilot."""
    groups = {}
    for row in rows:
        groups.setdefault(norm(row.get("artist", "")), []).append(row)
    keys = sorted(groups)
    selected = []
    while keys and len(selected) < limit:
        remaining = []
        for key in keys:
            if groups[key] and len(selected) < limit:
                selected.append(groups[key].pop(0))
            if groups[key]:
                remaining.append(key)
        keys = remaining
    return selected


def licence_evidence(parsed, expected):
    corpus = " ".join(parsed.text + parsed.title_text +
                      [m["content"] for m in parsed.meta] +
                      [x["href"] + " " + x["text"] for x in parsed.links]).casefold()
    markers = LICENSE_MARKERS[expected]
    hits = [marker for marker in markers if marker in corpus]
    return {"expected_license": expected, "matching_markers": hits,
            "license_match": bool(hits)}


def probe(candidate, session, sleep_seconds=0.25):
    original = candidate.get("original_fma_url", "")
    timestamp = datetime.now(timezone.utc).isoformat()
    result = {
        "source_row_index": candidate.get("source_row_index"),
        "record_id": candidate.get("record_id"),
        "original_fma_url": original,
        "expected_title": candidate.get("title", ""),
        "expected_artist": candidate.get("artist", ""),
        "expected_album": candidate.get("album", ""),
        "expected_license": candidate.get("license", ""),
        "checked_at_utc": timestamp,
        "crosswalk_status": "quarantined",
    }
    parsed_url = urlparse(original)
    if parsed_url.scheme not in {"http", "https"} or parsed_url.hostname not in ALLOWED_HOSTS:
        result["reason"] = "invalid_or_untrusted_original_url"
        return result
    try:
        response = session.get(original, timeout=(10, 20), allow_redirects=True, stream=True)
        final = urlparse(response.url)
        result.update({"http_status": response.status_code, "final_url": response.url})
        if final.scheme != "https" or final.hostname not in ALLOWED_HOSTS:
            result["reason"] = "redirected_outside_fma_https"
            response.close()
            return result
        if response.status_code != 200:
            result["reason"] = "source_page_http_not_200"
            response.close()
            return result
        chunks, size = [], 0
        for chunk in response.iter_content(16384):
            if not chunk:
                continue
            size += len(chunk)
            if size > MAX_BODY:
                result["reason"] = "source_page_exceeds_size_limit"
                response.close()
                return result
            chunks.append(chunk)
        response.close()
        body = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
        parser = PageParser()
        parser.feed(body)
        result["page_title"] = " ".join(parser.title_text).strip()
        result["canonical_url"] = urljoin(response.url, parser.canonical) if parser.canonical else None
        if result["canonical_url"]:
            canonical = urlparse(result["canonical_url"])
            if canonical.hostname not in ALLOWED_HOSTS or canonical.scheme != "https":
                result["reason"] = "untrusted_canonical_url"
                return result
        page_corpus = norm(" ".join(parser.title_text + parser.text +
                                    [m["content"] for m in parser.meta]))
        expected_title, expected_artist = norm(result["expected_title"]), norm(result["expected_artist"])
        title_match = bool(expected_title and expected_title in page_corpus)
        artist_match = bool(expected_artist and expected_artist in page_corpus)
        result["title_match"] = title_match
        result["artist_match"] = artist_match
        result["license_evidence"] = licence_evidence(parser, result["expected_license"])
        result["page_evidence_sha256"] = hashlib.sha256(body.encode("utf-8")).hexdigest()
        if not title_match or not artist_match:
            result["reason"] = "track_or_artist_identity_not_confirmed"
        elif not result["license_evidence"]["license_match"]:
            result["reason"] = "expected_license_not_visible_on_source_page"
        else:
            result["crosswalk_status"] = "pilot_match_requires_review"
            result["reason"] = "metadata_match_only_not_legal_clearance"
    except requests.RequestException as exc:
        result["reason"] = "source_page_request_error"
        result["error_type"] = type(exc).__name__
    except Exception as exc:
        result["reason"] = "source_page_parse_error"
        result["error_type"] = type(exc).__name__
    if sleep_seconds:
        time.sleep(sleep_seconds)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--sleep", type=float, default=0.25)
    args = parser.parse_args()
    if not 1 <= args.limit <= MAX_PILOT_LIMIT:
        parser.error(f"--limit must be between 1 and {MAX_PILOT_LIMIT} for the pilot")
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines() if line.strip()]
    sample = select_sample(rows, args.limit)
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=3, connect=2, read=2, status=3, backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504), allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True)))
    session.headers.update({"User-Agent": "Psychic-FMA-metadata-crosswalk/0.1"})
    results = [probe(row, session, args.sleep) for row in sample]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    output = args.output_dir / "source_page_crosswalk_pilot.jsonl"
    output.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in results), encoding="utf-8")
    counts = {}
    for row in results:
        counts[row["reason"]] = counts.get(row["reason"], 0) + 1
    report = {
        "schema_version": 1, "pilot_limit": args.limit, "rows_probed": len(results),
        "crosswalk_status_counts": counts,
        "pilot_is_not_full_crosswalk": True,
        "audio_downloaded": False, "labels_created": 0,
        "policy": "No pilot match is legal clearance or authorisation for audio acquisition.",
        "result_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    }
    (args.output_dir / "source_page_crosswalk_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
