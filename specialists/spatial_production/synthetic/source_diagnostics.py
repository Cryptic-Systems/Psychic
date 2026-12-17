"""Pairwise diagnostics on synthetic source references.

Spectral similarity and inter-channel level signatures are engineering proxies
for controlled experiments. They are not psychoacoustic masking estimates,
source-separation scores, or human perceptual judgements.
"""
from __future__ import annotations

import json
import math
import wave
from pathlib import Path


def _read(path: Path):
    with wave.open(str(path), "rb") as wf:
        if wf.getnchannels() != 2 or wf.getsampwidth() != 2 or wf.getcomptype() != "NONE":
            raise ValueError(f"{path}: expected uncompressed stereo PCM16 WAV")
        rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    left, right = [], []
    for i in range(0, len(raw), 4):
        left.append(int.from_bytes(raw[i:i+2], "little", signed=True) / 32768.0)
        right.append(int.from_bytes(raw[i+2:i+4], "little", signed=True) / 32768.0)
    if not left:
        raise ValueError(f"{path}: no audio frames")
    return rate, left, right


def _goertzel_power(samples, rate: int, frequency: float) -> float:
    omega = 2.0 * math.pi * frequency / rate
    coeff = 2.0 * math.cos(omega)
    q1 = q2 = 0.0
    for sample in samples:
        q0 = sample + coeff * q1 - q2
        q2, q1 = q1, q0
    return max(0.0, q1*q1 + q2*q2 - coeff*q1*q2)


def _spectral_profile(left, right, rate: int, bins: int = 64):
    low = max(40.0, rate / len(left))
    high = min(8000.0, rate * 0.45)
    if high <= low:
        raise ValueError("audio is too short for spectral profile")
    frequencies = [low * (high / low) ** (i / (bins - 1)) for i in range(bins)]
    powers = []
    for frequency in frequencies:
        powers.append(_goertzel_power(left, rate, frequency) +
                      _goertzel_power(right, rate, frequency))
    total = sum(powers)
    return [p / total for p in powers] if total > 1e-20 else [0.0] * bins


def _cosine(a, b):
    aa = sum(x*x for x in a)
    bb = sum(x*x for x in b)
    if aa <= 1e-24 or bb <= 1e-24:
        return None
    return sum(x*y for x, y in zip(a, b)) / math.sqrt(aa*bb)


def _spatial_signature(left, right, rate: int, window_s: float = 0.1):
    size = max(1, int(rate * window_s))
    ild = []
    for start in range(0, len(left), size):
        l = left[start:start+size]
        r = right[start:start+size]
        lr = math.sqrt(sum(x*x for x in l) / len(l)) if l else 0.0
        rr = math.sqrt(sum(x*x for x in r) / len(r)) if r else 0.0
        if lr > 1e-8 or rr > 1e-8:
            ild.append(20.0 * math.log10(max(lr, 1e-12) / max(rr, 1e-12)))
    if not ild:
        return {"mean_ild_db": None, "ild_std_db": None}
    mean = sum(ild) / len(ild)
    variance = sum((x-mean)**2 for x in ild) / len(ild)
    return {"mean_ild_db": mean, "ild_std_db": math.sqrt(variance)}


def analyze_reference_directory(reference_dir: str | Path) -> dict:
    """Compare all source-reference pairs and return explicitly qualified proxies."""
    root = Path(reference_dir)
    manifest = json.loads((root / "references.json").read_text(encoding="utf-8"))
    sources = []
    for row in manifest["sources"]:
        rate, left, right = _read(root / row["file"])
        sources.append({
            "source_index": row["source_index"],
            "recipe": row["recipe"],
            "spectral_profile": _spectral_profile(left, right, rate),
            "spatial_signature": _spatial_signature(left, right, rate),
        })
    pairs = []
    for i in range(len(sources)):
        for j in range(i + 1, len(sources)):
            a, b = sources[i], sources[j]
            ma, mb = a["spatial_signature"]["mean_ild_db"], b["spatial_signature"]["mean_ild_db"]
            pairs.append({
                "source_a": a["source_index"],
                "source_b": b["source_index"],
                "spectral_profile_cosine_similarity": _cosine(
                    a["spectral_profile"], b["spectral_profile"]),
                "mean_ild_distance_db": abs(ma - mb) if ma is not None and mb is not None else None,
                "interpretation": "construction-level spectral and ILD proxies only",
            })
    return {
        "schema_version": 1,
        "analysis": "synthetic_source_pair_diagnostics",
        "sources": [{k: v for k, v in row.items() if k != "spectral_profile"}
                    for row in sources],
        "pairs": pairs,
        "observability": {
            "spectral_overlap": "coarse_log_frequency_profile_similarity_proxy",
            "spatial_distinctness": "mean_windowed_ild_distance_proxy",
            "perceptual_masking": "not_observable_without_validated_psychoacoustic_model_or_listening",
            "perceptual_source_separation": "not_observable_without_human_validation",
        },
        "limitations": [
            "Goertzel profile uses a coarse fixed log-frequency grid and is not a masking model",
            "ILD ignores interaural timing, frequency-dependent panning, and room effects",
            "spectral similarity can be high for sources that remain perceptually distinguishable",
            "diagnostics apply to dry pre-width/pre-reverb synthetic references only",
        ],
    }
