"""Windowed pair diagnostics for controlled synthetic source references.

All outputs are engineering proxies over generated dry references. They are
not perceptual masking, audibility, separation, or localization judgments.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

try:
    from .source_diagnostics import _cosine, _read, _spectral_profile
    from .movement_evidence import summarize_movement_evidence
except ImportError:
    from source_diagnostics import _cosine, _read, _spectral_profile
    from movement_evidence import summarize_movement_evidence


def _window_signature(left, right, rate: int, bins: int):
    if not left:
        return {"profile": None, "mean_ild_db": None, "rms": 0.0}
    rms_l = math.sqrt(sum(x*x for x in left) / len(left))
    rms_r = math.sqrt(sum(x*x for x in right) / len(right))
    rms = math.sqrt((rms_l*rms_l + rms_r*rms_r) / 2.0)
    if rms < 1e-8:
        return {"profile": None, "mean_ild_db": None, "rms": rms}
    ild = 20.0 * math.log10(max(rms_l, 1e-12) / max(rms_r, 1e-12))
    # Taper each window to reduce spectral leakage at analysis boundaries.
    n = len(left)
    taper = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (n - 1))
             for i in range(n)] if n > 1 else [1.0]
    tapered_l = [x*w for x, w in zip(left, taper)]
    tapered_r = [x*w for x, w in zip(right, taper)]
    return {
        "profile": _spectral_profile(tapered_l, tapered_r, rate, bins=bins),
        "mean_ild_db": ild,
        "rms": rms,
    }


def analyze_temporal_reference_directory(
    reference_dir: str | Path,
    window_s: float = 0.25,
    hop_s: float = 0.125,
    bins: int = 64,
) -> dict:
    """Return aligned per-window source signatures and pairwise time series."""
    if not math.isfinite(window_s) or window_s <= 0:
        raise ValueError("window_s must be finite and > 0")
    if not math.isfinite(hop_s) or hop_s <= 0:
        raise ValueError("hop_s must be finite and > 0")
    if not isinstance(bins, int) or bins < 2:
        raise ValueError("bins must be an integer >= 2")

    root = Path(reference_dir)
    manifest = json.loads((root / "references.json").read_text(encoding="utf-8"))
    rows = []
    common_rate = None
    common_frames = None
    for source in manifest["sources"]:
        rate, left, right = _read(root / source["file"])
        if common_rate is None:
            common_rate, common_frames = rate, len(left)
        elif rate != common_rate or len(left) != common_frames:
            raise ValueError("source references must have identical sample rates and frame counts")
        rows.append({"source_index": source["source_index"], "left": left, "right": right})

    if not rows or common_rate is None:
        raise ValueError("reference manifest contains no sources")
    window = max(2, int(round(window_s * common_rate)))
    hop = max(1, int(round(hop_s * common_rate)))
    if window > common_frames:
        raise ValueError("window_s exceeds reference duration")

    starts = list(range(0, common_frames - window + 1, hop))
    signatures = []
    for row in rows:
        signatures.append([
            _window_signature(row["left"][start:start+window],
                              row["right"][start:start+window],
                              common_rate, bins)
            for start in starts
        ])

    # Per-source trajectories expose two independent causes of apparent change:
    # spatial ILD movement and changing spectral content/envelope. Neither alone
    # licenses a perceptual movement judgement.
    source_tracks = []
    for row, windows in zip(rows, signatures):
        ild = [w["mean_ild_db"] for w in windows]
        rms = [w["rms"] for w in windows]
        adjacent_similarity = [None]
        for previous, current in zip(windows, windows[1:]):
            adjacent_similarity.append(
                _cosine(previous["profile"], current["profile"])
                if previous["profile"] is not None and current["profile"] is not None
                else None)
        valid_ild = [x for x in ild if x is not None]
        ild_delta = [abs(b-a) for a, b in zip(valid_ild, valid_ild[1:])]
        valid_similarity = [x for x in adjacent_similarity if x is not None]
        source_tracks.append({
            "source_index": row["source_index"],
            "ild_db_by_window": ild,
            "absolute_ild_step_db": ild_delta,
            "rms_by_window": rms,
            "adjacent_spectral_similarity": adjacent_similarity,
            "mean_absolute_ild_step_db": (sum(ild_delta)/len(ild_delta) if ild_delta else None),
            "mean_adjacent_spectral_similarity": (sum(valid_similarity)/len(valid_similarity) if valid_similarity else None),
            "interpretation": "independent spatial/content change proxies; not a movement classifier",
            "movement_evidence": summarize_movement_evidence({
                "ild_db_by_window": ild,
                "rms_by_window": rms,
                "adjacent_spectral_similarity": adjacent_similarity,
            }),
        })

    pair_results = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            spectral_series = []
            ild_series = []
            for a, b in zip(signatures[i], signatures[j]):
                spectral_series.append(
                    _cosine(a["profile"], b["profile"])
                    if a["profile"] is not None and b["profile"] is not None
                    else None)
                ild_series.append(
                    abs(a["mean_ild_db"] - b["mean_ild_db"])
                    if a["mean_ild_db"] is not None and b["mean_ild_db"] is not None
                    else None)
            valid_spectral = [x for x in spectral_series if x is not None]
            valid_ild = [x for x in ild_series if x is not None]
            pair_results.append({
                "source_a": rows[i]["source_index"],
                "source_b": rows[j]["source_index"],
                "spectral_similarity_by_window": spectral_series,
                "absolute_ild_distance_db_by_window": ild_series,
                "valid_spectral_windows": len(valid_spectral),
                "mean_spectral_similarity": (
                    sum(valid_spectral) / len(valid_spectral) if valid_spectral else None),
                "max_spectral_similarity": max(valid_spectral) if valid_spectral else None,
                "valid_ild_windows": len(valid_ild),
                "mean_absolute_ild_distance_db": (
                    sum(valid_ild) / len(valid_ild) if valid_ild else None),
            })

    return {
        "schema_version": 1,
        "analysis": "synthetic_temporal_source_pair_diagnostics",
        "window_s": window / common_rate,
        "hop_s": hop / common_rate,
        "window_count": len(starts),
        "window_start_s": [start / common_rate for start in starts],
        "pairs": pair_results,
        "source_tracks": source_tracks,
        "observability": {
            "time_varying_spectral_similarity": "windowed_coarse_log_frequency_proxy",
            "time_varying_spatial_difference": "per-source_windowed_broadband_ild_trajectory_proxy",
            "time_varying_content": "adjacent_window_spectral_similarity_and_rms_proxies",
            "movement_vs_content_causality": "not_observable_from_proxies_alone",
            "temporal_masking": "not_observable_without_validated_psychoacoustic_model_or_listening",
            "perceptual_source_separation": "not_observable_without_human_validation",
        },
        "limitations": [
            "analysis uses dry pre-width/pre-reverb synthetic references",
            "broadband ILD is not frequency-dependent localization and ignores timing cues",
            "windowed spectral similarity is not a simultaneous masking or audibility model",
            "source content and envelopes can change spectral signatures independently of pan; level changes can make windowed estimates unstable",
            "an ILD trajectory is a spatial-change proxy, not proof of intentional source movement",
            "spectral change alongside ILD change is a confound indicator, not a causal decomposition",
            "short or silent windows abstain rather than emit a similarity estimate",
            "synthetic source construction is not human perceptual ground truth",
        ],
    }
