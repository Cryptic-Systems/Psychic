#!/usr/bin/env python3
"""Safely bridge the independently licensed FMA archive feature checkpoint.

The archive catalogue is the licence authority for these records. No metadata
labels are fabricated: tracks without descriptions/tags contribute features
and provenance only, while the normal weak-supervision exporter handles labels.
"""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path
from urllib.parse import urlparse

ALLOWED={"CC0-1.0","CC-BY-4.0"}
def canonical_id(value):
    text=str(value).strip()
    if not text.isdigit(): raise ValueError(f"invalid FMA track id: {value!r}")
    return str(int(text))

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def bridge(base_path, archive_path, candidates_path, out_features, out_metadata, report_path):
    base=load(base_path); archive=load(archive_path); inventory=load(candidates_path)
    if base.get("dataset")!="atoof/fma-music-descriptions" or base.get("schema_version")!=1:
        raise ValueError("base feature checkpoint schema/dataset mismatch")
    if archive.get("dataset")!="FMA" or archive.get("schema_version")!=1:
        raise ValueError("archive feature checkpoint schema/dataset mismatch")
    candidate_rows=inventory.get("candidates")
    if not isinstance(candidate_rows,list): raise ValueError("candidate inventory missing candidates")
    candidates={}
    for item in candidate_rows:
        tid=canonical_id(item.get("track_id"))
        if item.get("source_dataset")!="FMA" or item.get("license") not in ALLOWED:
            continue
        if tid in candidates: raise ValueError(f"duplicate candidate inventory track {tid}")
        candidates[tid]=item
    merged={canonical_id(r["track_id"]):r for r in base.get("records",[])}
    metadata=[]
    skipped_existing=0
    quarantined=[]
    seen=set()
    for raw in archive.get("records",[]):
        tid=canonical_id(raw.get("track_id"))
        if tid in seen: raise ValueError(f"duplicate archive track {tid}")
        seen.add(tid)
        candidate=candidates.get(tid)
        if not candidate: raise ValueError(f"{tid}: absent from allowlisted FMA inventory")
        if raw.get("license") not in ALLOWED or raw.get("license")!=candidate.get("license"):
            raise ValueError(f"{tid}: archive/inventory licence mismatch")
        if raw.get("artist")!=candidate.get("artist") or raw.get("title")!=candidate.get("title"):
            raise ValueError(f"{tid}: archive/inventory attribution metadata mismatch")
        track_url = candidate.get("track_url")
        # CC-BY requires a usable track page for attribution. For CC0, the
        # checksum-pinned official FMA metadata row is sufficient licence
        # evidence even when the legacy catalogue omitted a track URL.
        valid_track_url = (
            isinstance(track_url, str)
            and track_url.startswith("https://")
            and urlparse(track_url).hostname
                in {"freemusicarchive.org", "www.freemusicarchive.org"}
        )
        if raw.get("license") == "CC-BY-4.0" and not valid_track_url:
            quarantined.append({
                "track_id": tid,
                "reason": "cc_by_missing_or_invalid_fma_track_page_for_attribution",
                "license": raw.get("license"),
            })
            continue
        if track_url and not valid_track_url:
            quarantined.append({
                "track_id": tid,
                "reason": "invalid_fma_track_page_host",
                "license": raw.get("license"),
            })
            continue
        features=raw.get("features")
        if not isinstance(features,list) or len(features)!=19 or any(
            isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<=x<=1 for x in features
        ): raise ValueError(f"{tid}: invalid 19-feature vector")
        digest=raw.get("audio_sha256","")
        if len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"{tid}: invalid SHA-256")
        if not str(raw.get("member","")).startswith("fma_large/") or not str(raw["member"]).endswith(".mp3"):
            raise ValueError(f"{tid}: invalid archive member path")
        if tid in merged:
            old=merged[tid]
            if old.get("audio_sha256")!=digest or old.get("features")!=features:
                raise ValueError(f"{tid}: conflicting feature record already exists")
            skipped_existing+=1
            continue
        merged[tid]={
            "track_id":tid,"artist":raw["artist"],"title":raw["title"],
            "attribution":f"FMA catalogue audit; licence {raw['license']} ({raw.get('license_source','')})",
            "original_page":track_url if valid_track_url else "","audio_sha256":digest,"features":features,
            "heuristic":raw.get("heuristic",{})
        }
        metadata.append({
            "track_id":tid,"title":raw["title"],"artist":raw["artist"],
            "description":"","tags":[],"genre_tags":[],"attribution":"",
            "original_page":track_url if valid_track_url else "","license":raw["license"],
            "license_name":("Creative Commons Attribution 4.0 International" if raw["license"]=="CC-BY-4.0" else "CC0 1.0 Universal"),
            "license_url":("https://creativecommons.org/licenses/by/4.0/" if raw["license"]=="CC-BY-4.0" else "https://creativecommons.org/publicdomain/zero/1.0/"),
            "license_status":"catalogue_verified","commercial_use":True,
            "attribution_required":raw["license"]=="CC-BY-4.0","share_alike":False,
            "license_source_url":(
                track_url if valid_track_url else
                inventory.get("archive_url", "https://os.unil.cloud.switch.ch/fma/fma_metadata.zip")
            ),
            "license_source":(
                raw.get("license_source","")
                + (f"; official FMA metadata archive SHA-1 {inventory.get('archive_sha1', 'unrecorded')}; track ID {tid}"
                   if not valid_track_url else "")
            ),
            "metadata_source":"FMA catalogue allowlist; no descriptive tags supplied"
        })
    # Guard against silently changing the base corpus and duplicate output rows.
    out={"dataset":base["dataset"],"schema_version":1,
         "records":[merged[k] for k in sorted(merged,key=lambda x:int(x))]}
    Path(out_features).parent.mkdir(parents=True,exist_ok=True)
    Path(out_features).write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    Path(out_metadata).parent.mkdir(parents=True,exist_ok=True)
    Path(out_metadata).write_text("".join(json.dumps(x,sort_keys=True)+"\n" for x in metadata),encoding="utf-8")
    report={"archive_records_seen":len(seen),"archive_records_added":len(metadata),
            "already_identical_records":skipped_existing,
            "quarantined_records":len(quarantined),"quarantine":quarantined,
            "combined_feature_records":len(out["records"]),
            "license_allowlist":["CC0-1.0","CC-BY-4.0"],
            "metadata_labels_fabricated":False,"heuristics_are_gold":False,
            "raw_audio_copied":False}
    Path(report_path).parent.mkdir(parents=True,exist_ok=True)
    Path(report_path).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2,sort_keys=True))
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-features",required=True); p.add_argument("--archive-features",required=True)
    p.add_argument("--candidates",required=True); p.add_argument("--output-features",required=True)
    p.add_argument("--output-metadata",required=True); p.add_argument("--report",required=True)
    a=p.parse_args()
    bridge(a.base_features,a.archive_features,a.candidates,a.output_features,a.output_metadata,a.report)
if __name__=="__main__": main()
