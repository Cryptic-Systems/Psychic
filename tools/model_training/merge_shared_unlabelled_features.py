#!/usr/bin/env python3
"""Append shared unlabelled feature records to a silver-first corpus safely.

No labels are inferred here. Native heuristic output remains a correlated
signal diagnostic and is not copied into targets or weak_sources.
"""
from __future__ import annotations
import argparse, json
from collections import Counter
from pathlib import Path

def read_jsonl(path: Path) -> list[dict]:
    rows=[]
    for n,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
        if not line.strip(): continue
        row=json.loads(line)
        if not isinstance(row,dict): raise ValueError(f"{path}:{n}: expected object")
        rows.append(row)
    return rows

def adapt(base: Path, shared: Path, output: Path, report_path: Path) -> dict:
    rows=read_jsonl(base)
    additions=read_jsonl(shared)
    ids={r.get("record_id") for r in rows}
    if None in ids or len(ids)!=len(rows): raise ValueError("base record_id missing or duplicated")
    versions={r.get("feature_schema_version",1) for r in rows}
    if len(versions)!=1 or next(iter(versions)) not in (1,2):
        raise ValueError("base corpus must use one supported feature schema")
    schema_version=next(iter(versions))
    feature_count=19 if schema_version==1 else 23
    for row in rows:
        if row.get("feature_schema_version",1)!=schema_version or not isinstance(row.get("features"),list) or len(row["features"])!=feature_count:
            raise ValueError("base corpus feature schema or dimensions are inconsistent")
    group_splits={}
    for row in rows:
        g=row.get("split_group_id"); s=row.get("split")
        if not isinstance(g,str) or s not in {"train","validation","test"}: raise ValueError("invalid base split grouping")
        if group_splits.setdefault(g,s)!=s: raise ValueError(f"base split leakage: {g}")
    added=0
    for row in additions:
        rid=row.get("record_id")
        if not isinstance(rid,str) or not rid: raise ValueError("shared record_id missing")
        if rid in ids: raise ValueError(f"record_id already exists in base corpus: {rid}")
        features=row.get("features")
        row_schema=row.get("feature_schema_version",1)
        if row_schema!=schema_version or not isinstance(features,list) or len(features)!=feature_count:
            raise ValueError(f"{rid}: expected {feature_count} features for schema v{schema_version}")
        if row.get("split") not in {"train","validation","test"}: raise ValueError(f"{rid}: invalid split")
        if not isinstance(row.get("track_group_id"),str) or not row["track_group_id"]: raise ValueError(f"{rid}: missing track_group_id")
        if not isinstance(row.get("split_group_id"),str) or not row["split_group_id"]: raise ValueError(f"{rid}: missing split_group_id")
        provenance=row.get("provenance")
        if not isinstance(provenance,dict) or provenance.get("license") not in {"CC0-1.0","CC-BY-4.0"}: raise ValueError(f"{rid}: invalid license provenance")
        g=row["split_group_id"]; s=row["split"]
        if g in group_splits and group_splits[g]!=s: raise ValueError(f"{rid}: split-group leakage for {g}")
        group_splits[g]=s
        # Keep the native heuristic for diagnostics, but never turn it into a
        # weak label: it is derived from the same signal measurements.
        row["weak_sources"]={}
        row["targets"]={"bass_character":None}
        row["record_role"]="unlabelled_shared_audio"
        rows.append(row); ids.add(rid); added+=1
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text("".join(json.dumps(r,sort_keys=True,allow_nan=False)+"\n" for r in rows),encoding="utf-8")
    report={"base_records":len(rows)-added,"shared_records_added":added,"combined_records":len(rows),
      "split_counts":dict(sorted(Counter(r["split"] for r in rows).items())),
      "feature_schema_version":schema_version,"feature_count":feature_count,
      "new_records_unlabelled":True,"native_heuristic_counted_as_independent_evidence":False,
      "silver_labels_created":0,"gold_labels_created":0,"artist_split_leakage":False}
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path); p.add_argument("shared_features",type=Path)
    p.add_argument("--output",type=Path,required=True); p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    try: print(json.dumps(adapt(a.base,a.shared_features,a.output,a.report),indent=2))
    except (OSError,ValueError,json.JSONDecodeError) as e: p.error(str(e))
if __name__=="__main__": main()
