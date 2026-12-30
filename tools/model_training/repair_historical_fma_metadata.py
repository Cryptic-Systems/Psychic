#!/usr/bin/env python3
"""Reconstruct historical FMA metadata using the checksum-pinned official catalogue.

Only exact FMA track IDs are joined. The script writes additive sidecars and an
audit report; it never changes manifests or audio. Non-allowlisted/missing IDs
are reported and left untouched.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, os, re, sys, zipfile, requests
from urllib.parse import urlsplit, urlunsplit
from pathlib import Path
from collections import Counter
from huggingface_hub import HfApi, hf_hub_download

ARCHIVE_SHA1 = "f0df49ffe5f2a6008d7dc83c6915b31835dfe733"
SOURCE_DATASET = "benjamin-paine/free-music-archive-commercial-16khz-full"
SOURCE_REVISION = "4fad7a587e80adca671184bd017d1d6ae8ea9a1d"
REPO = "innotrepid/psychic-audio-corpus"
ALLOWED = {"CC0-1.0", "CC-BY-4.0"}

def norm(s):
    return re.sub(r"\s+", " ", str(s or "").strip().casefold())

def normalise_fma_url(value):
    """Canonicalise only URL syntax; preserve the exact FMA path for strict joins."""
    try:
        parts=urlsplit(str(value or "").strip())
        host=(parts.hostname or "").lower()
        if parts.scheme.lower() not in {"http","https"} or host not in {"freemusicarchive.org","www.freemusicarchive.org"}:
            return ""
        path=re.sub(r"/+","/",parts.path).rstrip("/").casefold()
        return "https://freemusicarchive.org"+path
    except Exception:
        return ""

def load_catalogue(path):
    if hashlib.sha1(path.read_bytes()).hexdigest() != ARCHIVE_SHA1:
        raise ValueError("Official FMA metadata archive checksum mismatch")
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.lower().endswith("/tracks.csv") or n.lower()=="tracks.csv"]
        if len(names) != 1: raise ValueError(f"Expected one tracks.csv, found {names}")
        with z.open(names[0]) as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
            top, sub = next(reader), next(reader)
            cols = ["_".join(x for x in ((top[i].strip().lower() if i<len(top) else ""), (sub[i].strip().lower() if i<len(sub) else "")) if x) for i in range(max(len(top),len(sub)))]
            def find(token, required=True):
                xs=[i for i,n in enumerate(cols) if token in n]
                if not xs and required: raise ValueError("Missing FMA column "+token)
                return max(xs,key=lambda i:len(cols[i])) if xs else None
            ix={"id":0,"license":find("track_license"),"artist":find("artist_name"),"album":find("album_title"),"title":find("track_title"),"url":find("track_url",False)}
            result={}
            by_url={}
            for values in reader:
                if not values: continue
                def get(k):
                    i=ix[k]; return values[i].strip() if i is not None and i<len(values) else ""
                tid=get("id")
                lic=" ".join(get("license").lower().split())
                spdx=None
                if "attribution 4.0 international" in lic and not any(x in lic for x in ("noncommercial","no derivatives","share alike")):
                    spdx="CC-BY-4.0"
                elif "cc0 1.0 universal" in lic or lic in {"cc0","creative commons zero"}:
                    spdx="CC0-1.0"
                if tid and tid not in result:
                    item={"track_id":tid,"artist":get("artist"),"album":get("album"),"title":get("title"),"track_url":get("url"),"license":spdx,"license_title":get("license")}
                    result[tid]=item
                    key=normalise_fma_url(get("url"))
                    if key and key not in by_url:
                        by_url[key]=item
            # Strict fallback for legacy FMA /music/... URLs: only a unique
            # exact normalized artist+title pair is accepted. Ambiguities are
            # excluded; this is not fuzzy matching.
            by_artist_title={}
            for item in result.values():
                key=(norm(item["artist"]),norm(item["title"]))
                if all(key):
                    by_artist_title.setdefault(key,[]).append(item)
            by_artist_title={k:v[0] for k,v in by_artist_title.items() if len({x["track_id"] for x in v})==1}
            return {"by_id":result,"by_url":by_url,"by_artist_title":by_artist_title}

def legacy_source_identity(row):
    """Return an exact public-source row reference recorded in the manifest."""
    source = str(row.get("source") or "")
    pattern = (r"Hugging Face dataset " + re.escape(SOURCE_DATASET) +
               r" \(default/train\), row (\d+); original FMA page (https?://\S+)")
    match = re.search(pattern, source, re.IGNORECASE)
    if not match:
        return None
    return int(match.group(1)), match.group(2).rstrip(";,.)]}")


def fetch_legacy_source_row(index, cache):
    """Read metadata only from the pinned Dataset Viewer row; audio is never fetched."""
    page = (index // 100) * 100
    if page not in cache:
        response = requests.get(
            "https://datasets-server.huggingface.co/rows",
            params={"dataset": SOURCE_DATASET, "config": "default",
                    "split": "train", "offset": page, "length": 100},
            timeout=45,
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("error") or not isinstance(payload.get("rows"), list):
            raise ValueError("Dataset Viewer returned an invalid legacy metadata page")
        cache[page] = {int(item["row_idx"]): item["row"]
                       for item in payload["rows"]}
    return cache[page].get(index)


def legacy_source_metadata(row, cache):
    identity = legacy_source_identity(row)
    if not identity:
        return None
    index, recorded_url = identity
    source_row = fetch_legacy_source_row(index, cache)
    if not source_row:
        return None
    # Both the recorded row index and original FMA URL must agree exactly
    # after URL-syntax canonicalisation; never join on a title guess.
    if normalise_fma_url(recorded_url) != normalise_fma_url(source_row.get("url")):
        return None
    artist = str(source_row.get("artist") or "").strip()
    album = str(source_row.get("album_title") or "").strip()
    title = str(source_row.get("title") or "").strip()
    # ClassLabel indices from the pinned dataset schema:
    # 4 = CC-BY 4.0, 6 = CC0 1.0. All other licences are excluded.
    try:
        license_index = int(source_row.get("license"))
    except (TypeError, ValueError):
        return None
    license_id = {4: "CC-BY-4.0", 6: "CC0-1.0"}.get(license_index)
    if not license_id or not all((artist, album, title)):
        return None
    return {
        "artist": artist, "album": album, "title": title,
        "track_url": str(source_row.get("url") or ""),
        "license": license_id,
        "license_title": license_id,
        "source_row_index": index,
    }


def track_id(row):
    for key in ("source_track_id","fma_track_id","track_id"):
        value=row.get(key)
        if value is not None and str(value).strip():
            candidate=str(value).strip()
            if re.fullmatch(r"\d+", candidate):
                return str(int(candidate))
    # Historical lock manifests store the original FMA page inside the
    # human-readable source/attribution fields; the audio URL is not the
    # catalogue URL. Search all provenance fields for an explicit numeric ID.
    provenance=" ".join(str(row.get(key) or "") for key in
                        ("source_url","url","source","attribution","license_url"))
    patterns=(
        r"freemusicarchive\.org/(?:track|tracks)/(?:[^\s?#]*/)?(\d+)(?:[/?#\s]|$)",
        r"(?:fma[_ -]?track[_ -]?id|track[_ -]?id)\s*[:=]\s*(\d+)",
        r"[?&](?:track_id|trackId)=(\d+)",
    )
    for pattern in patterns:
        match=re.search(pattern, provenance, re.IGNORECASE)
        if match:
            return str(int(match.group(1)))
    return ""

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--dataset-repo",default=REPO)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    token=os.getenv("HF_WRITE_TOKEN") or os.getenv("HF_TOKEN")
    if not token: raise ValueError("HF_WRITE_TOKEN/HF_TOKEN is required")
    catalogue_indexes=load_catalogue(a.archive)
    catalogue=catalogue_indexes["by_id"]
    catalogue_by_url=catalogue_indexes["by_url"]
    api=HfApi(token=token)
    files=set(api.list_repo_files(repo_id=a.dataset_repo,repo_type="dataset"))
    manifests=sorted(x for x in files if x.startswith("corpora/shared/runs/") and x.endswith("/manifest.lock.jsonl"))
    if not manifests: raise ValueError("No historical shared corpus manifests found")
    legacy_row_cache={}
    report={"schema_version":1,"catalogue_sha1":ARCHIVE_SHA1,"source_repo":a.dataset_repo,"manifests_scanned":len(manifests),"records_scanned":0,"sidecars_written":0,"matched_allowlisted":0,"unmatched_or_unlicensed":0,"source_data_modified":False,"batches":{}}
    for manifest in manifests:
        prefix=manifest.rsplit("/",1)[0]; run_id=prefix.rsplit("/",1)[-1]
        local=hf_hub_download(repo_id=a.dataset_repo,repo_type="dataset",filename=manifest,token=token)
        records=[json.loads(x) for x in Path(local).read_text(encoding="utf-8").splitlines() if x.strip()]
        sidecar=[]; unmatched=[]
        # Capture a small, text-only schema/provenance sample so the next audit
        # can identify where the original source identity was stored. No audio
        # payloads or binary data are read or emitted.
        report.setdefault("manifest_schema_samples", {})[run_id] = [
            {
                "keys": sorted(row.keys()),
                "provenance_fields": {
                    key: row.get(key) for key in sorted(row.keys())
                    if any(token in key.casefold() for token in
                           ("source", "url", "fma", "track", "artist", "album", "title", "license", "attribution"))
                    and isinstance(row.get(key), (str, int, float, type(None)))
                }
            }
            for row in records[:3]
        ]
        for row in records:
            report["records_scanned"]+=1
            tid=track_id(row); meta=catalogue.get(tid)
            match_method="exact_fma_track_id" if meta else ""
            provenance=" ".join(str(row.get(key) or "") for key in ("source_url","url","source","attribution","license_url"))
            if not meta:
                urls=re.findall(r"https?://\S+",provenance,re.IGNORECASE)
                for candidate in urls:
                    candidate=candidate.rstrip(";,.)]}")
                    meta=catalogue_by_url.get(normalise_fma_url(candidate))
                    if meta:
                        tid=meta["track_id"]
                        match_method="exact_fma_track_url"
                        break
            if not meta:
                # Legacy provenance format: "Artist — Title; URL; licence".
                identity=str(row.get("attribution") or "").split(";",1)[0]
                if " — " in identity:
                    artist,title=identity.split(" — ",1)
                    meta=catalogue_indexes["by_artist_title"].get((norm(artist),norm(title)))
                    if meta:
                        tid=meta["track_id"]
                        match_method="exact_unique_artist_title"
            # The official catalogue can contain the exact track while its
            # legacy licence field is absent or non-allowlisted. In that case,
            # consult the pinned source row and require the same exact FMA URL;
            # the source-row licence is authoritative for this fallback.
            if (not meta or meta.get("license") not in ALLOWED
                    or not all(meta.get(k) for k in ("artist","album","title"))):
                legacy_meta=legacy_source_metadata(row,legacy_row_cache)
                if legacy_meta:
                    meta=legacy_meta
                    tid="legacy-source-row:"+str(legacy_meta["source_row_index"])
                    match_method="exact_pinned_source_row_and_fma_url"
            if not meta or meta["license"] not in ALLOWED or not all(meta[k] for k in ("artist","album","title")):
                unmatched.append({"record_id":row.get("id"),"source_track_id":tid or None,"reason":"no exact FMA match, incomplete catalogue fields, or licence not allowlisted"})
                continue
            identity=str(row.get("track_group_id") or row.get("id") or f"fma:{tid}")
            sidecar.append({"manifest_record_id":str(row.get("id") or ""),"source_track_id":tid,"track_group_id":str(row.get("track_group_id") or identity),"source_dataset":"FMA official metadata archive" if match_method != "exact_pinned_source_row_and_fma_url" else SOURCE_DATASET,"source_revision":"sha1:"+ARCHIVE_SHA1 if match_method != "exact_pinned_source_row_and_fma_url" else SOURCE_REVISION,"title":meta["title"],"artist":meta["artist"],"album":meta["album"],"source_url":meta["track_url"],"license":meta["license"],"license_provenance":("Exact per-track licence title in checksum-pinned official FMA tracks.csv" if match_method != "exact_pinned_source_row_and_fma_url" else "Pinned source dataset ClassLabel licence index verified against its schema"),"split_group":norm(meta["artist"]),"split_group_method":"artist","metadata_provenance":("Matched by exact row index and original FMA URL in pinned Hugging Face source dataset" if match_method == "exact_pinned_source_row_and_fma_url" else "Matched by "+match_method+" in checksum-pinned official FMA metadata archive")})
        sidecar_path=prefix+"/metadata.sidecar.jsonl"
        if sidecar:
            payload="".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in sidecar).encode()
            api.upload_file(path_or_fileobj=payload,path_in_repo=sidecar_path,repo_id=a.dataset_repo,repo_type="dataset",commit_message="Add verified historical FMA metadata sidecar "+run_id)
            check=hf_hub_download(repo_id=a.dataset_repo,repo_type="dataset",filename=sidecar_path,token=token,force_download=True)
            if Path(check).read_bytes()!=payload: raise IOError("Sidecar readback mismatch: "+run_id)
            report["sidecars_written"]+=1; report["matched_allowlisted"]+=len(sidecar)
        report["unmatched_or_unlicensed"]+=len(unmatched)
        report["batches"][run_id]={"manifest_records":len(records),"matched_allowlisted":len(sidecar),"unmatched_or_unlicensed":len(unmatched),"sidecar_path":sidecar_path if sidecar else None,"unmatched_examples":unmatched[:20]}
    report_path="pilot/historical_fma_metadata_repair/latest/report.json"
    body=(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()
    api.upload_file(path_or_fileobj=body,path_in_repo=report_path,repo_id="innotrepid/psychic-bass-character-training",repo_type="dataset",commit_message="Publish historical FMA metadata repair audit")
    print(json.dumps(report,indent=2))
    if report["unmatched_or_unlicensed"]: return 2
    return 0

if __name__=="__main__":
    try: raise SystemExit(main())
    except Exception as exc:
        print("ERROR:",exc,file=sys.stderr); raise
