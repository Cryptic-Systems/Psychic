#!/usr/bin/env python3
"""Probe Psychic's bass-character heuristic on controlled synthetic bass.

Creates four recipe-labelled WAV families, runs the native feature extractor,
and reports agreement/abstention. Synthetic recipe labels are never exported
as real-corpus gold or silver labels.
"""
from __future__ import annotations
import argparse, json, math, random, struct, subprocess, tempfile, wave
from collections import Counter
from pathlib import Path

RATE=48000
DURATION=8.0
LABELS=("deep_sub_dominant","upper_bass_dominant","transient_weighted","broad_or_balanced")

def sample_value(label: str, t: float, rng: random.Random, variant: int) -> float:
    if label=="deep_sub_dominant":
        f=38+variant*3
        x=.42*math.sin(2*math.pi*f*t)+.27*math.sin(2*math.pi*(f*1.48)*t)+.035*math.sin(2*math.pi*180*t)
    elif label=="upper_bass_dominant":
        f=105+variant*12
        x=.38*math.sin(2*math.pi*f*t)+.29*math.sin(2*math.pi*(f*1.62)*t)+.025*math.sin(2*math.pi*42*t)
    elif label=="transient_weighted":
        beat=0.5
        phase=t%beat
        env=math.exp(-phase*(17+variant*2))
        x=.72*env*math.sin(2*math.pi*(72+variant*8)*t)
        x+=.18*math.exp(-phase*65)*math.sin(2*math.pi*950*t)
    else:
        freqs=(42+variant*2,78+variant*3,125+variant*4,190+variant*5)
        x=sum(.19*math.sin(2*math.pi*f*t) for f in freqs)
    return max(-.95,min(.95,x))

def write_wav(path: Path,label: str,variant: int):
    rng=random.Random(991+variant)
    frames=bytearray()
    for i in range(int(RATE*DURATION)):
        t=i/RATE
        x=sample_value(label,t,rng,variant)
        # Low-level deterministic noise prevents artificial digital silence.
        x+=rng.uniform(-.001,.001)
        frames.extend(struct.pack("<h",int(max(-1,min(1,x))*32767)))
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(frames)

def run(extractor: Path, wav_path: Path) -> dict:
    p=subprocess.run([str(extractor),str(wav_path)],capture_output=True,text=True)
    if p.returncode: raise RuntimeError(p.stderr.strip() or f"extractor exit {p.returncode}")
    result=json.loads(p.stdout)
    return result if isinstance(result,dict) else {"features":result}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--extractor",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--variants-per-class",type=int,default=8)
    a=p.parse_args()
    if not a.extractor.is_file(): p.error("native extractor not found")
    if not 2<=a.variants_per_class<=100: p.error("variants-per-class must be in [2,100]")
    matrix={truth:Counter() for truth in LABELS}; rows=[]
    with tempfile.TemporaryDirectory(prefix="psychic-synthetic-bass-") as td:
        root=Path(td)
        for truth in LABELS:
            for variant in range(a.variants_per_class):
                wav_path=root/f"{truth}-{variant}.wav"
                write_wav(wav_path,truth,variant)
                result=run(a.extractor,wav_path)
                heuristic=result.get("heuristic") or {}
                pred=heuristic.get("label","indeterminate")
                if pred not in (*LABELS,"indeterminate"): pred="invalid_output"
                matrix[truth][pred]+=1
                rows.append({"recipe_label":truth,"prediction":pred,
                  "confidence":heuristic.get("confidence"),"variant":variant,
                  "features":result.get("features")})
    total=len(rows); correct=sum(matrix[k][k] for k in LABELS)
    classified=sum(v for k,c in matrix.items() for label,v in c.items() if label!="indeterminate")
    report={"experiment":"controlled_synthetic_bass_native_heuristic_probe",
      "examples":total,"variants_per_class":a.variants_per_class,
      "recipe_label_agreement":correct/total if total else 0,
      "coverage":classified/total if total else 0,
      "confusion_matrix":{k:dict(sorted(v.items())) for k,v in matrix.items()},
      "synthetic_labels_are_real_audio_ground_truth":False,
      "real_corpus_labels_created":0,
      "interpretation":"A feasibility diagnostic only; success on synthetic recipes does not establish accuracy on licensed real recordings."}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps({"report":report,"examples":rows},indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
if __name__=="__main__": main()
