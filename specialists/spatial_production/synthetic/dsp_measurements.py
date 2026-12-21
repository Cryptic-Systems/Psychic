"""Transparent stereo measurements for PCM16 WAVs.

These are signal measurements/proxies, not perceptual judgements. Depth and
source separation are deliberately abstained from without stronger evidence.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path


def _read_stereo_pcm16(path: str | Path):
    with wave.open(str(path), "rb") as wf:
        if wf.getnchannels() != 2 or wf.getsampwidth() != 2 or wf.getcomptype() != "NONE":
            raise ValueError("expected uncompressed stereo PCM16 WAV")
        rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    count = len(raw) // 4
    left, right = [], []
    for i in range(count):
        l = int.from_bytes(raw[i * 4:i * 4 + 2], "little", signed=True) / 32768.0
        r = int.from_bytes(raw[i * 4 + 2:i * 4 + 4], "little", signed=True) / 32768.0
        left.append(l)
        right.append(r)
    return rate, left, right


def _rms(values):
    return math.sqrt(sum(x * x for x in values) / len(values)) if values else 0.0


MIN_WINDOW_RMS_RELATIVE = 0.03


def measure_stereo(path: str | Path, window_s: float = 0.1) -> dict:
    """Return width/correlation/balance and a windowed pan trajectory.

    Width uses an M/S energy ratio. Pan is an RMS ILD proxy. Both depend on
    programme material and are not calibrated perceptual scales.
    """
    if window_s <= 0:
        raise ValueError("window_s must be positive")
    rate, left, right = _read_stereo_pcm16(path)
    if not left:
        raise ValueError("audio file contains no frames")
    mid = [(l + r) * 0.5 for l, r in zip(left, right)]
    side = [(l - r) * 0.5 for l, r in zip(left, right)]
    mid_energy = sum(x * x for x in mid)
    side_energy = sum(x * x for x in side)
    denom = math.sqrt(sum(x * x for x in left) * sum(x * x for x in right))
    correlation = (sum(l * r for l, r in zip(left, right)) / denom) if denom > 1e-15 else None
    rms_l, rms_r = _rms(left), _rms(right)
    balance_db = 20 * math.log10(max(rms_l, 1e-12) / max(rms_r, 1e-12))
    window = max(1, int(round(window_s * rate)))
    pan = []
    window_levels = []
    for start in range(0, len(left), window):
        l_rms = _rms(left[start:start + window])
        r_rms = _rms(right[start:start + window])
        combined_rms = math.sqrt((l_rms * l_rms + r_rms * r_rms) * 0.5)
        window_levels.append((start, l_rms, r_rms, combined_rms))
    peak_window_rms = max((item[3] for item in window_levels), default=0.0)
    for start, l_rms, r_rms, combined_rms in window_levels:
        valid = combined_rms >= peak_window_rms * MIN_WINDOW_RMS_RELATIVE and peak_window_rms > 1e-12
        ild_db = 20 * math.log10(max(l_rms, 1e-12) / max(r_rms, 1e-12))
        pan.append({"start_s": start / rate, "ild_db": ild_db,
                    "window_rms": combined_rms, "valid": valid})
    return {
        "schema_version": 1,
        "sample_rate_hz": rate,
        "duration_s": len(left) / rate,
        "width_proxy": {
            "mid_side_energy_ratio_db": 10 * math.log10(max(side_energy, 1e-20) / max(mid_energy, 1e-20)),
            "interpretation": "M/S side-to-mid energy ratio; content-dependent, not perceived width"
        },
        "interchannel_correlation": correlation,
        "channel_balance_db_left_over_right": balance_db,
        "pan_trajectory_ild_proxy": pan,
        "pan_window_validity": {
            "relative_rms_threshold": MIN_WINDOW_RMS_RELATIVE,
            "valid_windows": sum(point["valid"] for point in pan),
            "total_windows": len(pan),
            "rule": "exclude windows below 3% of peak window RMS from ILD trajectory summaries",
        },
        "observability": {
            "width": "measured_proxy",
            "placement": "windowed_ild_proxy",
            "movement": "trajectory_available_not_perceptual_judgement",
            "depth": "not_observable_from_these_measurements",
            "ambience": "not_observable_from_these_measurements",
            "source_separation": "not_observable_without_source_references_or_validated_model"
        },
        "limitations": [
            "M/S ratio and inter-channel correlation depend on source content and mastering",
            "ILD is a level-difference proxy and omits frequency-dependent timing cues",
            "pan trajectory can be confounded by source content, dynamics, and masking",
            "no physical distance, room decay, or perceptual separation is inferred"
        ]
    }
