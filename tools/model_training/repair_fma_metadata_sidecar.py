#!/usr/bin/env python3
"""Create an additive catalogue/split-group sidecar for an existing FMA batch."""
import argparse,json,os,re,sys,time
from collections import Counter
import requests
from huggingface_hub import HfApi
API="https://datasets-server.huggingface.co"
def norm(s): return re.sub(r"\s+"," ",str(s or "").strip().casefold())
def main():
 p=argparse.ArgumentParser()
 for flag in ["source-dataset","source-revision","dataset-repo","run-id","license-url"]: p.add_argument("--"+flag,required=True)
 p.add_argument("--split",default="train");p.add_argument("--offset",type=int,required=True);p.add_argument("--limit",type=int,required=True)
 a=p.parse_args();token=os.getenv("HF_WRITE_TOKEN") or os.getenv("HF_TOKEN")
 if not token: raise ValueError("HF_WRITE_TOKEN required")
 if a.offset<0 or not 1<=a.limit<=500: raise ValueError("invalid offset/limit")
 if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}",a.run_id): raise ValueError("invalid run id")
 s=requests.Session();rows=[];cursor=a.offset
 while len(rows)<a.limit:
  n=min(100,a.limit-len(rows));params={"dataset":a.source_dataset,"config":"default","split":a.split,"offset":cursor,"length":n}
  r=s.get(API+"/rows",params=params,timeout=(20,90))
  if r.status_code>=500: time.sleep(2);r=s.get(API+"/rows",params=params,timeout=(20,90))
  r.raise_for_status();page=r.json().get("rows",[])
  if not page: break
  rows.extend(page);cursor+=len(page)
  if len(page)<n: break
 records=[]
 for item in rows[:a.limit]:
  row=item.get("row") or {}
  if row.get("license_url")!=a.license_url: raise ValueError("source row does not match required CC0 licence")
  artist=str(row.get("artist") or "").strip();album=str(row.get("album") or "").strip();title=str(row.get("title") or "").strip();tid=row.get("fma_track_id")
  if not all([artist,album,title]) or tid is None: raise ValueError("missing catalogue metadata")
  row_index=item.get("row_idx",item.get("rowIdx"))
  if row_index is None: raise ValueError("source row is missing its stable row index")
  source_identity=f"{a.source_dataset}:default:{a.split}:{row_index}"
  manifest_record_id="hf-audio-"+__import__("hashlib").sha256(source_identity.encode("utf-8")).hexdigest()[:20]
  records.append({"source_dataset":a.source_dataset,"source_revision":a.source_revision,"source_split":a.split,
   "source_row_index":row_index,"source_identity":source_identity,"track_group_id":source_identity,
   "manifest_record_id":manifest_record_id,"source_track_id":str(tid),"title":title,"artist":artist,"album":album,
   "genres":row.get("genres") or [],"license_url":row.get("license_url"),"source_url":row.get("source_url"),
   "split_group":norm(artist),"split_group_method":"artist",
   "metadata_provenance":"Copied from source dataset row. Publisher attributes CC0-1.0 based on FMA metadata; not independently re-verified per artist."})
 if len(records)!=a.limit: raise ValueError(f"expected {a.limit} rows, got {len(records)}")
 prefix=f"corpora/shared/runs/{a.run_id}";sidecar="".join(json.dumps(x,ensure_ascii=False,sort_keys=True)+"\n" for x in records)
 audit={"schema_version":1,"run_id":a.run_id,"source_dataset":a.source_dataset,"source_revision":a.source_revision,
  "source_offset":a.offset,"records":len(records),"unique_track_ids":len({x["source_track_id"] for x in records}),
  "unique_split_groups":len({x["split_group"] for x in records}),
  "split_group_method_counts":dict(Counter(x["split_group_method"] for x in records)),
  "grouping_policy":"artist-first; album fallback; track fallback",
  "license_caveat":"Publisher reports CC0-1.0 based on FMA metadata; per-artist rights were not independently re-verified.",
  "original_manifest_and_audio_modified":False}
 api=HfApi(token=token)
 source_info=api.dataset_info(repo_id=a.source_dataset)
 if source_info.sha!=a.source_revision:
  raise ValueError(f"source revision mismatch: requested {a.source_revision}, current {source_info.sha}")
 audit["source_revision_verified"]=source_info.sha
 sidecar_bytes=sidecar.encode()
 audit_bytes=(json.dumps(audit,indent=2,sort_keys=True)+"\n").encode()
 sidecar_path=prefix+"/metadata.sidecar.jsonl";audit_path=prefix+"/metadata-repair.audit.json"
 api.upload_file(path_or_fileobj=sidecar_bytes,path_in_repo=sidecar_path,repo_id=a.dataset_repo,repo_type="dataset",commit_message="Add FMA metadata sidecar "+a.run_id)
 api.upload_file(path_or_fileobj=audit_bytes,path_in_repo=audit_path,repo_id=a.dataset_repo,repo_type="dataset",commit_message="Add FMA metadata repair audit "+a.run_id)
 from huggingface_hub import hf_hub_download
 for path,expected in [(sidecar_path,sidecar_bytes),(audit_path,audit_bytes)]:
  local=hf_hub_download(repo_id=a.dataset_repo,repo_type="dataset",filename=path,token=token,force_download=True)
  with open(local,"rb") as fh: actual=fh.read()
  if actual!=expected: raise IOError("Hugging Face read-back verification failed for "+path)
 audit["upload_readback_verified"]=True
 audit_bytes=(json.dumps(audit,indent=2,sort_keys=True)+"\n").encode()
 api.upload_file(path_or_fileobj=audit_bytes,path_in_repo=audit_path,repo_id=a.dataset_repo,repo_type="dataset",commit_message="Record verified FMA metadata sidecar readback "+a.run_id)
 local=hf_hub_download(repo_id=a.dataset_repo,repo_type="dataset",filename=audit_path,token=token,force_download=True)
 with open(local,"rb") as fh: actual=fh.read()
 if actual!=audit_bytes: raise IOError("Hugging Face audit read-back verification failed")
 print(json.dumps(audit,indent=2))
if __name__=="__main__":
 try: main()
 except Exception as e: print("ERROR:",e,file=sys.stderr);raise
