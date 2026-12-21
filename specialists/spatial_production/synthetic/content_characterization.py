"""Bounded, audio-derived source-content descriptors for offline Spatial research.

These are engineering proxies, not source identity or perceptual labels. The
implementation uses fixed 256-sample non-overlapping frames and 12 Goertzel
frequency probes; it does not inspect generator metadata.
"""
from __future__ import annotations

import math
from pathlib import Path

try:
    from .dsp_measurements import _read_stereo_pcm16
except ImportError:
    from dsp_measurements import _read_stereo_pcm16

FRAME_SIZE = 256
HOP_SIZE = 256
SPECTRAL_BINS = (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64)


def _percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * fraction
    lower = int(position)
    upper = min(len(ordered) - 1, lower + 1)
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def _goertzel_power(samples: list[float], coefficient: float) -> float:
    previous = 0.0
    previous2 = 0.0
    for sample in samples:
        current = sample + coefficient * previous - previous2
        previous2, previous = previous, current
    return max(0.0, previous2 * previous2 + previous * previous
               - coefficient * previous * previous2)


def extract_content_features(audio_path: str | Path) -> dict[str, float]:
    """Return fixed-schema content descriptors from stereo PCM16 audio."""
    rate, left, right = _read_stereo_pcm16(audio_path)
    if len(left) < FRAME_SIZE:
        raise ValueError("audio is too short for content characterization")

    peak = max(max(abs(x) for x in left), max(abs(x) for x in right))
    total_energy = sum(x*x for x in left) + sum(x*x for x in right)
    total_count = len(left) + len(right)
    overall_rms = math.sqrt(total_energy / total_count) if total_count else 0.0
    crest = 20.0 * math.log10(max(peak, 1e-12) / max(overall_rms, 1e-12))

    crossings = 0
    for channel in (left, right):
        crossings += sum((a < 0.0) != (b < 0.0) for a, b in zip(channel, channel[1:]))
    zero_crossing_rate = crossings / max(1, 2 * (len(left) - 1))

    window = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (FRAME_SIZE - 1))
              for i in range(FRAME_SIZE)]
    coefficients = {k: 2.0 * math.cos(2.0 * math.pi * k / FRAME_SIZE)
                    for k in SPECTRAL_BINS}
    rms_frames: list[float] = []
    spectrum = [0.0 for _ in SPECTRAL_BINS]
    frame_count = 0
    for start in range(0, len(left) - FRAME_SIZE + 1, HOP_SIZE):
        l_frame = left[start:start + FRAME_SIZE]
        r_frame = right[start:start + FRAME_SIZE]
        frame_energy = sum(x*x for x in l_frame) + sum(x*x for x in r_frame)
        rms_frames.append(math.sqrt(frame_energy / (2.0 * FRAME_SIZE)))
        for channel in (l_frame, r_frame):
            tapered = [sample * window[i] for i, sample in enumerate(channel)]
            for bin_index, k in enumerate(SPECTRAL_BINS):
                spectrum[bin_index] += _goertzel_power(tapered, coefficients[k]) / 2.0
        frame_count += 1

    if frame_count == 0:
        raise ValueError("audio contains no complete characterization frames")
    spectrum = [value / frame_count for value in spectrum]
    power_sum = sum(spectrum)
    if power_sum <= 1e-20:
        flatness = 0.0
        centroid = 0.0
    else:
        floor = 1e-20
        geometric = math.exp(sum(math.log(max(value, floor)) for value in spectrum)
                             / len(spectrum))
        arithmetic = power_sum / len(spectrum)
        flatness = geometric / max(arithmetic, floor)
        frequencies = [k * rate / FRAME_SIZE for k in SPECTRAL_BINS]
        centroid = sum(f * p for f, p in zip(frequencies, spectrum)) / power_sum

    rms_mean = sum(rms_frames) / len(rms_frames)
    rms_variance = sum((x - rms_mean) ** 2 for x in rms_frames) / len(rms_frames)
    rms_cv = math.sqrt(rms_variance) / max(rms_mean, 1e-12)
    # Use one PCM16 LSB as the noise floor and log-compress the ratio.
    # The raw p95/p50 ratio can explode when a decaying/percussive tail has
    # a zero median frame, destabilizing a standardized model on valid audio.
    transient_ratio_raw = (
        _percentile(rms_frames, 0.95)
        / max(_percentile(rms_frames, 0.50), 1.0 / 32768.0)
    )
    transient_ratio = math.log1p(transient_ratio_raw)

    return {
        "content_zero_crossing_rate": zero_crossing_rate,
        "content_crest_factor_db": crest,
        "content_rms_envelope_cv": rms_cv,
        "content_transient_ratio": transient_ratio,
        "content_spectral_flatness": flatness,
        "content_spectral_centroid_hz": centroid,
    }
