#!/usr/bin/env python3
"""Acquire individually verified Uncommon Ear CC0 music and extract Psychic features."""
from __future__ import annotations
import argparse, hashlib, ipaddress, json, os, random, re, subprocess, time
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse
import requests

API = "https://api.uncommonear.com/v1"
MAX_BYTES = 100 * 1024 * 1024
MAX_DURATION = 20 * 60
CHECKPOINT_EVERY_DISCOVERY_CANDIDATES = 10

def checkpoint_due(pending_candidates, *, force=False):
    """Limit remote checkpoint commits while allowing explicit durability boundaries."""
    return force or pending_candidates >= CHECKPOINT_EVERY_DISCOVERY_CANDIDATES

def safe_https_url(value):
    if not isinstance(value, str): raise ValueError("missing URL")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname: raise ValueError("URL must use HTTPS")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith((".local", ".internal")):
        raise ValueError("private/local host rejected")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local: raise ValueError("private IP rejected")
    except ValueError as exc:
        if "rejected" in str(exc): raise
    return value

def api_get(session, path, params=None, *, max_attempts=6, max_retry_after=60):
    """GET with bounded retries, bounded waits, and visible request progress."""
    url = f"{API}{path}"
    for attempt in range(1, max_attempts + 1):
        print(f"API request start: {path}; attempt={attempt}/{max_attempts}", flush=True)
        try:
            response = session.get(url, params=params, timeout=(10, 45))
            if response.status_code == 429 or 500 <= response.status_code < 600:
                if attempt >= max_attempts:
                    response.raise_for_status()
                try:
                    requested_wait = float(response.headers.get("Retry-After", "0"))
                except (TypeError, ValueError):
                    requested_wait = 0
                backoff = min(30.0, 2.0 ** (attempt - 1))
                wait_seconds = min(max_retry_after, max(6.0, requested_wait, backoff))
                print(f"API transient HTTP {response.status_code}: {path}; retrying in {wait_seconds:.1f}s", flush=True)
                time.sleep(wait_seconds + random.uniform(0, min(1.0, wait_seconds * 0.1)))
                continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise ValueError("API returned non-object response")
            print(f"API request complete: {path}; status={response.status_code}", flush=True)
            return payload
        except (requests.Timeout, requests.ConnectionError) as exc:
            if attempt >= max_attempts:
                raise
            wait_seconds = min(30.0, 2.0 ** (attempt - 1))
            print(f"API network error: {path}; {type(exc).__name__}; retrying in {wait_seconds:.1f}s", flush=True)
            time.sleep(wait_seconds + random.uniform(0, min(1.0, wait_seconds * 0.1)))
    raise RuntimeError(f"API request exhausted retry budget: {path}")

def verified_track(track):
    lic, terms = track.get("license") or {}, track.get("terms") or {}
    if track.get("kind") != "music": return False, "not_music"
    if lic.get("id") != "cc0": return False, "license_not_cc0"
    if lic.get("status") != "verified": return False, "license_not_source_verified"
    if terms.get("commercial") is not True or terms.get("share_alike") is not False:
        return False, "terms_inconsistent_with_cc0"
    if str(lic.get("url") or "").rstrip("/") != "https://creativecommons.org/publicdomain/zero/1.0":
        return False, "unexpected_license_url"
    if not track.get("source_page") or not track.get("page_url"): return False, "missing_provenance_page"
    if not str(track.get("artist") or "").strip(): return False, "missing_creator_identity"
    try: safe_https_url(track.get("original_url"))
    except ValueError: return False, "missing_or_unsafe_original_audio_url"
    duration = track.get("duration_s")
    if not isinstance(duration, (int, float)) or not 5 <= duration <= MAX_DURATION:
        return False, "duration_out_of_range"
    return True, "accepted"

def artist_key(artist):
    """Normalize a creator name for cross-batch leakage prevention."""
    return " ".join(str(artist or "").casefold().split())

def split_for_artist(artist):
    bucket = int.from_bytes(hashlib.sha256(artist_key(artist).encode()).digest()[:8], "big") % 100
    return "train" if bucket < 70 else "validation" if bucket < 85 else "test"

def download_audio(session, url, destination):
    total = 0
    with session.get(url, stream=True, timeout=(20, 120), allow_redirects=True) as response:
        response.raise_for_status()
        safe_https_url(response.url)
        with destination.open("wb") as output:
            for chunk in response.iter_content(1024 * 1024):
                if not chunk: continue
                total += len(chunk)
                if total > MAX_BYTES: raise ValueError("audio exceeds 100 MiB limit")
                output.write(chunk)
    if total < 4096: raise ValueError("downloaded file is unexpectedly small")

def extract(track, audio_dir, extractor, session):
    track_id = str(track["id"])
    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", track_id)
    source, wav = audio_dir / f"{safe_id}.audio", audio_dir / f"{safe_id}.wav"
    try:
        download_audio(session, safe_https_url(track["original_url"]), source)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source),
            "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000",
            "-c:a", "pcm_f32le", "-f", "wav", str(wav)], check=True, capture_output=True, text=True)
        result = subprocess.run([str(extractor), str(wav)], check=True, capture_output=True, text=True)
        extracted = json.loads(result.stdout)
        values = extracted.get("features")
        if not isinstance(values, list) or len(values) != 19 or any(
            isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= 1 for x in values):
            raise ValueError("native extractor did not return 19 normalized features")
        return {"track_id": f"uncommon-ear:{track_id}", "features": values,
            "audio_sha256": digest, "artist": track["artist"].strip(),
            "title": str(track.get("title") or ""), "heuristic": extracted.get("heuristic", {}),
            "provenance": {"source": "Uncommon Ear", "catalog_id": track_id,
                "catalog_page": track["page_url"], "source_page": track["source_page"],
                "license": "CC0-1.0", "license_status": "verified",
                "license_url": track["license"]["url"], "license_name": track["license"]["name"],
                "terms": track["terms"], "credit_line": track.get("credit_line", ""),
                "audio_url_host": urlparse(track["original_url"]).hostname,
                "duration_s": track["duration_s"]}}
    finally:
        source.unlink(missing_ok=True); wav.unlink(missing_ok=True)

def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

class DurableCheckpoint:
    """Persist acquisition state to the private dataset after each completed track."""
    def __init__(self, repo_id, run_id, output_dir, token, resume=False):
        from huggingface_hub import HfApi, hf_hub_download
        self.repo_id = repo_id
        self.run_id = str(run_id)
        if not self.run_id.isdigit():
            raise ValueError("checkpoint run ID must contain digits only")
        self.output_dir = output_dir
        self.token = token
        self.path = f"pilot/uncommon_ear_checkpoints/run-{self.run_id}/checkpoint.json"
        self.api = HfApi(token=token)
        self.hf_hub_download = hf_hub_download
        self.state = None
        if resume:
            local = hf_hub_download(repo_id=repo_id, repo_type="dataset", filename=self.path, token=token)
            self.state = json.loads(Path(local).read_text(encoding="utf-8"))
            if self.state.get("schema_version") != 1:
                raise ValueError("unsupported acquisition checkpoint schema")
            if not isinstance(self.state.get("selected"), list) or not isinstance(self.state.get("processed_ids"), list):
                raise ValueError("checkpoint is missing required candidate/progress state")
            print("Resumed checkpoint run %s: %d/%d tracks processed" % (
                self.run_id, len(self.state.get("processed_ids", [])),
                len(self.state.get("selected", []))), flush=True)

    def save(self, state):
        payload = {"schema_version": 1, **state}
        local = self.output_dir / "checkpoint.json"
        write_json(local, payload)
        self.api.upload_file(
            path_or_fileobj=str(local), path_in_repo=self.path,
            repo_id=self.repo_id, repo_type="dataset",
            commit_message=f"Checkpoint Psychic acquisition run {self.run_id}",
        )
        self.state = payload
        print("Durable checkpoint saved: run=%s; processed=%d/%d" % (
            self.run_id, len(payload.get("processed_ids", [])),
            len(payload.get("selected", []))), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--max-tracks", type=int, default=12)
    p.add_argument("--extractor", type=Path, required=True)
    p.add_argument("--audio-dir", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--exclude-manifest", type=Path, required=True)
    p.add_argument("--checkpoint-repo", default="innotrepid/psychic-bass-character-training")
    p.add_argument("--checkpoint-run-id", required=True)
    p.add_argument("--resume-checkpoint", action="store_true")
    p.add_argument("--test-interrupt-after-discovery-candidates", type=int, default=0,
        help="TEST ONLY: stop after this many additional discovery candidates have been checkpointed")
    a = p.parse_args()
    if not 1 <= a.max_tracks <= 100: p.error("--max-tracks must be in [1, 100]")
    if a.test_interrupt_after_discovery_candidates < 0: p.error("test interruption count cannot be negative")
    if not a.extractor.is_file(): p.error(f"native extractor not found: {a.extractor}")
    key = os.environ.get("UNCOMMON_EAR_API_KEY", "")
    if not key.startswith("ue_"): raise SystemExit("UNCOMMON_EAR_API_KEY is missing or malformed")
    s = requests.Session(); s.headers.update({"Authorization": f"Bearer {key}", "User-Agent": "Psychic-Research/1.0"})
    a.audio_dir.mkdir(parents=True, exist_ok=True); a.output_dir.mkdir(parents=True, exist_ok=True)
    excluded_ids, excluded_hashes, excluded_artists = set(), set(), set()
    if a.exclude_manifest.is_file():
        manifest = json.loads(a.exclude_manifest.read_text(encoding="utf-8"))
        excluded_ids = set(manifest.get("track_ids", []))
        excluded_hashes = set(manifest.get("audio_sha256s", []))
        excluded_artists = {artist_key(x) for x in manifest.get("artist_names", []) if artist_key(x)}
    checkpoint = DurableCheckpoint(a.checkpoint_repo, a.checkpoint_run_id, a.output_dir, os.environ["HF_WRITE_TOKEN"], resume=a.resume_checkpoint)
    state = checkpoint.state
    diag = defaultdict(int)
    if state:
        selected = state["selected"]
        records = state.get("records", [])
        metadata = state.get("metadata", [])
        failures = state.get("failures", [])
        processed_ids = set(state.get("processed_ids", []))
        diag.update(state.get("diagnostics", {}))
        cursor = state.get("discovery_cursor")
        pending_page = state.get("pending_page")
        pending_offset = int(state.get("pending_page_offset", 0))
        pending_next_cursor = state.get("pending_next_cursor")
        discovery_complete = bool(state.get("discovery_complete", False))
    else:
        selected, records, metadata, failures, processed_ids = [], [], [], [], set()
        cursor, pending_page, pending_offset, pending_next_cursor = None, None, 0, None
        discovery_complete = False
        print("Starting CC0 acquisition: target=%d; historical track IDs=%d; audio hashes=%d; artist identities=%d" % (a.max_tracks, len(excluded_ids), len(excluded_hashes), len(excluded_artists)), flush=True)
    selected_artist_keys = {artist_key(x.get("artist")) for x in selected}
    discovery_candidates_this_run = 0
    pending_checkpoint_candidates = 0
    def persist_discovery(*, force=False):
        nonlocal pending_checkpoint_candidates
        if not checkpoint_due(pending_checkpoint_candidates, force=force):
            return
        checkpoint.save({"selected": selected, "records": records, "metadata": metadata,
            "failures": failures, "processed_ids": sorted(processed_ids),
            "diagnostics": dict(diag), "discovery_cursor": cursor,
            "pending_page": pending_page, "pending_page_offset": pending_offset,
            "pending_next_cursor": pending_next_cursor,
            "discovery_complete": discovery_complete})
        pending_checkpoint_candidates = 0
    if not discovery_complete:
        while len(selected) < a.max_tracks and diag["search_pages"] < 20:
            if pending_page is None:
                params = {"kind":"music","license":"cc0","commercial":"true","share_alike":"false","limit":50,"sort":"shuffle"}
                if cursor: params["cursor"] = cursor
                page = api_get(s, "/search", params)
                diag["search_pages"] += 1
                pending_page = page.get("tracks", [])
                pending_offset = 0
                pending_next_cursor = page.get("cursor")
                diag["catalog_total"] = int(page.get("total") or 0)
                print("Search page %d: %d results; selected=%d/%d" % (diag["search_pages"], len(pending_page), len(selected), a.max_tracks), flush=True)
                # Persist the page payload before making any per-track detail requests.
                persist_discovery(force=True)
            while pending_offset < len(pending_page) and len(selected) < a.max_tracks:
                summary = pending_page[pending_offset]
                tid = summary.get("id")
                diag["search_results"] += 1
                if not isinstance(tid, str) or not tid:
                    diag["missing_ids"] += 1
                elif f"uncommon-ear:{tid}" in excluded_ids:
                    diag["duplicate_track_id"] += 1
                elif any(str(x.get("id")) == tid for x in selected):
                    diag["duplicate_in_search"] += 1
                else:
                    detail = api_get(s, f"/tracks/{tid}")
                    track = detail.get("track", detail)
                    ok, reason = verified_track(track)
                    diag[f"detail_{reason}"] += 1
                    if diag["search_results"] % 10 == 0:
                        print("Catalogue progress: examined=%d; selected=%d/%d; latest_detail=%s" % (diag["search_results"], len(selected), a.max_tracks, reason), flush=True)
                    creator_key = artist_key(track.get("artist"))
                    if ok and creator_key in excluded_artists:
                        diag["historical_artist_excluded"] += 1
                        ok = False
                    if ok and creator_key in selected_artist_keys:
                        diag["duplicate_artist_in_batch"] += 1
                        ok = False
                    if ok:
                        selected.append(track)
                        selected_artist_keys.add(creator_key)
                        diag["selected"] += 1
                    time.sleep(6.1)
                pending_offset += 1
                # Batch remote commits: a runner interruption may replay at most nine
                # candidates, while page boundaries and test interruptions force a save.
                pending_checkpoint_candidates += 1
                discovery_candidates_this_run += 1
                interrupt_now = bool(a.test_interrupt_after_discovery_candidates and discovery_candidates_this_run >= a.test_interrupt_after_discovery_candidates)
                persist_discovery(force=interrupt_now)
                if interrupt_now:
                    raise RuntimeError("TEST-ONLY interruption after durable discovery checkpoint; resume using this run number")
            if len(selected) >= a.max_tracks:
                discovery_complete = True
                pending_page, pending_next_cursor, pending_offset = None, None, 0
                persist_discovery(force=True)
                break
            cursor = pending_next_cursor
            pending_page, pending_next_cursor, pending_offset = None, None, 0
            if not cursor:
                discovery_complete = True
            persist_discovery(force=True)
            if cursor:
                time.sleep(6.1)
        if not discovery_complete and (len(selected) >= a.max_tracks or not cursor and pending_page is None or diag["search_pages"] >= 20):
            discovery_complete = True
            persist_discovery(force=True)
        print("Catalogue scan %s: selected=%d; beginning feature extraction" % ("complete" if discovery_complete else "paused at page limit", len(selected)), flush=True)
    else:
        print("Loaded %d verified candidates from completed discovery checkpoint" % len(selected), flush=True)
    seen_hashes = set(excluded_hashes) | {x["audio_sha256"] for x in records}
    for index, track in enumerate(selected, start=1):
        checkpoint_id = str(track.get("id"))
        if checkpoint_id in processed_ids:
            continue
        print("Feature extraction %d/%d: %s — %s" % (index, len(selected), track.get("artist", "unknown"), track.get("title", "untitled")), flush=True)
        try:
            row = extract(track, a.audio_dir, a.extractor, s)
            if row["audio_sha256"] in seen_hashes:
                diag["duplicate_audio_hash"] += 1
            else:
                seen_hashes.add(row["audio_sha256"])
                row["split"] = split_for_artist(row["artist"])
                row["track_group_id"] = row["track_id"]
                row["split_group_id"] = "artist:" + hashlib.sha256(artist_key(row["artist"]).encode()).hexdigest()[:20]
                records.append(row)
                tags = track.get("tags") or {}
                metadata.append({"track_id":row["track_id"],"title":row["title"],"artist":row["artist"],
                    "description":str(track.get("description") or ""),
                    "tags":[str(x) for group in ("genre","mood","use","instrument") for x in (tags.get(group) or [])],
                    "genre_tags":[str(x) for x in (tags.get("genre") or [])],
                    "attribution":str(track.get("credit_line") or ""),"original_page":track["source_page"],
                    "preview_url":str(track.get("preview_url") or ""),
                    "license":"CC0-1.0","license_source":track["source_page"],
                    "metadata_source":"Uncommon Ear track-level verified catalogue record"})
        except Exception as exc:
            failures.append({"catalog_id":track.get("id"),"error":str(exc)[:500]})
            print("Extraction failed for catalog ID %s: %s" % (track.get("id"), str(exc)[:240]), flush=True)
        else:
            print("Feature extraction complete: %d records retained so far" % len(records), flush=True)
        processed_ids.add(checkpoint_id)
        checkpoint.save({"selected": selected, "records": records, "metadata": metadata,
            "failures": failures, "processed_ids": sorted(processed_ids), "diagnostics": dict(diag)})
        time.sleep(6.1)
    split_by_artist = defaultdict(set)
    for row in records: split_by_artist[row["artist"].casefold().strip()].add(row["split"])
    if any(len(v)>1 for v in split_by_artist.values()): raise RuntimeError("artist split leakage detected")
    write_json(a.output_dir/"features.json",{"dataset":"uncommon-ear-cc0","schema_version":1,"records":records})
    (a.output_dir/"metadata.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in metadata),encoding="utf-8")
    report={"source":"Uncommon Ear API","license_policy":"CC0-1.0 only; track-level status verified",
        "historical_artist_exclusion_count":len(excluded_artists),
        "unique_artists_acquired":len({artist_key(x.get('artist')) for x in records}),
        "max_tracks":a.max_tracks,"diagnostics":dict(sorted(diag.items())),
        "deduplication":{"historical_track_ids":len(excluded_ids),"historical_audio_hashes":len(excluded_hashes),
            "new_audio_hashes":len(records)},
        "tracks_extracted":len(records),"tracks_failed":len(failures),"artist_split_leakage":False,
        "raw_audio_uploaded":False,"failures":failures,
        "records":[{"track_id":x["track_id"],"title":x["title"],"artist":x["artist"],
            "split":x["split"],"audio_sha256":x["audio_sha256"],"catalog_page":x["provenance"]["catalog_page"],
            "source_page":x["provenance"]["source_page"],"license":x["provenance"]["license"],
            "license_status":x["provenance"]["license_status"]} for x in records]}
    write_json(a.output_dir/"acquisition-report.json",report); print(json.dumps(report,indent=2,sort_keys=True), flush=True)
    return 0 if records else 2

if __name__ == "__main__": raise SystemExit(main())
