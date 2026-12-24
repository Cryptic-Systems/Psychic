"""Research-only adapter for the existing test-side Bark Tonality frame.

The adapter serializes supplied extractor output; it does not compute a PSD,
infer window metadata, or turn signal descriptors into perceptual labels.
"""
from __future__ import annotations

import math
from typing import Any, Mapping

from specialists.shared.evidence_contract import SCHEMA_VERSION

SPECIALIST_VERSION = "tonal-harmonic-evidence-0.2.0"
BAND_COUNT = 24
_FEATURES = {
    "partial_spectral_flatness": "ratio",
    "peak_prominence_db": "dB",
    "peak_energy_concentration": "ratio",
    "peak_frequency_hz": "Hz",
}
_HARMONICITY_STATUS = {
    "valid": "valid",
    "insufficient_bins": "insufficient_support",
    "insufficient_peaks": "insufficient_support",
    "insufficient_harmonics": "insufficient_support",
    "silence_or_below_floor": "abstained",
    "not_observable": "not_observable",
    "invalid_input": "invalid",
    "numerical_failure": "invalid",
}
_HARMONICITY_FEATURES = {
    "candidate_fundamental_hz": "Hz",
    "harmonic_peak_power_fraction": "ratio",
    "detected_peak_count": "count",
    "matched_harmonic_count": "count",
    "maximum_harmonic_index": "harmonic_index",
}
_STATUS = {
    "valid": "valid",
    "insufficient_resolution": "insufficient_support",
    "insufficient_bins": "insufficient_support",
    "silence_or_below_floor": "abstained",
    "not_observable": "not_observable",
    "invalid_input": "invalid",
    "numerical_failure": "invalid",
}


def _finite(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def to_shared_evidence_record(
    result: Mapping[str, Any],
    analysis_id: str,
    frame: Mapping[str, Any],
) -> dict:
    """Adapt one Bark frame with explicit PSD provenance and frame timing.

    Required frame metadata: frame_index, start_seconds, end_seconds,
    sample_rate_hz, fft_size, hop_size, window_id, psd_normalization,
    psd_reference. Frame time bounds must match the declared FFT and hop.
    Each band supplies status, valid_bin_count, expected_bin_count and the
    four extractor measurements. The coverage ratio is spectral-bin coverage,
    not temporal coverage or confidence.
    """
    if not isinstance(result, Mapping) or not isinstance(frame, Mapping):
        raise ValueError("result and frame must be mappings")
    if not isinstance(analysis_id, str) or not analysis_id.strip():
        raise ValueError("analysis_id is required")

    required = (
        "frame_index", "start_seconds", "end_seconds", "sample_rate_hz",
        "fft_size", "hop_size", "window_id", "psd_normalization", "psd_reference",
    )
    if any(key not in frame for key in required):
        raise ValueError("explicit frame and PSD metadata are required")
    if (isinstance(frame["frame_index"], bool) or
            not isinstance(frame["frame_index"], int) or
            frame["frame_index"] < 0 or frame["frame_index"] > 2**63 - 1):
        raise ValueError("frame_index must be a bounded non-negative integer")
    if (not _finite(frame["start_seconds"]) or
            not _finite(frame["end_seconds"]) or
            frame["start_seconds"] < 0 or
            frame["end_seconds"] <= frame["start_seconds"]):
        raise ValueError("frame time bounds must be finite and increasing")
    if (not _finite(frame["sample_rate_hz"]) or
            frame["sample_rate_hz"] < 8000 or frame["sample_rate_hz"] > 384000):
        raise ValueError("sample_rate_hz must be finite and within 8-384 kHz")
    if (isinstance(frame["fft_size"], bool) or
            not isinstance(frame["fft_size"], int) or
            frame["fft_size"] < 8 or frame["fft_size"] > 65536 or
            frame["fft_size"] % 2):
        raise ValueError("fft_size must be even and within extractor bounds")
    if (isinstance(frame["hop_size"], bool) or
            not isinstance(frame["hop_size"], int) or
            frame["hop_size"] < 1 or frame["hop_size"] > frame["fft_size"]):
        raise ValueError("hop_size must be an integer in [1, fft_size]")
    expected_start = frame["frame_index"] * frame["hop_size"] / frame["sample_rate_hz"]
    expected_duration = frame["fft_size"] / frame["sample_rate_hz"]
    tolerance = max(1.0e-9, expected_duration * 1.0e-6)
    if (abs(frame["start_seconds"] - expected_start) > tolerance or
            abs((frame["end_seconds"] - frame["start_seconds"]) - expected_duration) > tolerance):
        raise ValueError("frame timing does not match frame_index, hop_size and FFT size")
    for key in ("window_id", "psd_normalization", "psd_reference"):
        if not isinstance(frame[key], str) or not frame[key].strip():
            raise ValueError(f"{key} must be explicit and non-empty")

    bands = result.get("bands")
    if not isinstance(bands, (list, tuple)) or len(bands) != BAND_COUNT:
        raise ValueError("result must contain exactly 24 Bark bands")

    evidence = []
    for band_index, band in enumerate(bands):
        if not isinstance(band, Mapping):
            raise ValueError(f"band {band_index} must be a mapping")
        raw_status = band.get("status")
        if raw_status not in _STATUS:
            raise ValueError(f"band {band_index} has unknown extractor status")
        observations = band.get("valid_bin_count")
        expected = band.get("expected_bin_count")
        if (isinstance(observations, bool) or not isinstance(observations, int) or
                observations < 0 or isinstance(expected, bool) or
                not isinstance(expected, int) or expected < 0 or observations > expected):
            raise ValueError(f"band {band_index} has invalid bin support")
        coverage = observations / expected if expected else 0.0
        status = _STATUS[raw_status]
        for feature, unit in _FEATURES.items():
            value = band.get(feature)
            if raw_status == "valid":
                if not _finite(value):
                    raise ValueError(f"valid band {band_index} requires finite {feature}")
                serialized = float(value)
            else:
                serialized = None
            evidence.append({
                "evidence_id": f"tonal-frame-{frame['frame_index']}-b{band_index:02d}-{feature}",
                "name": f"tonal_harmonic.bark_band_{band_index:02d}.{feature}",
                "value": serialized,
                "unit": unit,
                "status": status,
                "time_scope": {
                    "kind": "frame",
                    "frame_index": frame["frame_index"],
                    "start_seconds": float(frame["start_seconds"]),
                    "end_seconds": float(frame["end_seconds"]),
                },
                "support": {"observations": observations, "coverage": coverage},
                "provenance": {
                    "origin": "dsp_proxy",
                    "reference": (
                        f"{frame['psd_reference']};window={frame['window_id']};"
                        f"normalization={frame['psd_normalization']};"
                        f"fft={frame['fft_size']};hop={frame['hop_size']};"
                        f"rate={frame['sample_rate_hz']}"
                    ),
                },
                "confidence": None,
            })

    harmonicity = result.get("harmonicity")
    if not isinstance(harmonicity, Mapping):
        raise ValueError("explicit harmonicity result is required")
    harmonicity_status = harmonicity.get("status")
    if harmonicity_status not in _HARMONICITY_STATUS:
        raise ValueError("unknown harmonicity estimator status")
    detected = harmonicity.get("detected_peak_count")
    matched = harmonicity.get("matched_harmonic_count")
    maximum_harmonic = harmonicity.get("maximum_harmonic_index")
    if (isinstance(detected, bool) or not isinstance(detected, int) or detected < 0 or
            isinstance(matched, bool) or not isinstance(matched, int) or matched < 0 or
            matched > detected or isinstance(maximum_harmonic, bool) or
            not isinstance(maximum_harmonic, int) or maximum_harmonic < 0):
        raise ValueError("invalid harmonicity peak support")
    harmonicity_evidence_status = _HARMONICITY_STATUS[harmonicity_status]
    harmonicity_support = {
        "observations": detected,
        "coverage": matched / detected if detected else 0.0,
    }
    for feature, unit in _HARMONICITY_FEATURES.items():
        value = harmonicity.get(feature)
        if harmonicity_status == "valid":
            if not _finite(value):
                raise ValueError(f"valid harmonicity requires finite {feature}")
            serialized = float(value)
        else:
            serialized = None
        evidence.append({
            "evidence_id": f"tonal-frame-{frame['frame_index']}-harmonicity-{feature}",
            "name": f"tonal_harmonic.harmonicity.{feature}",
            "value": serialized,
            "unit": unit,
            "status": harmonicity_evidence_status,
            "time_scope": {
                "kind": "frame",
                "frame_index": frame["frame_index"],
                "start_seconds": float(frame["start_seconds"]),
                "end_seconds": float(frame["end_seconds"]),
            },
            "support": harmonicity_support,
            "provenance": {
                "origin": "dsp_proxy",
                "reference": (
                    f"{frame['psd_reference']};window={frame['window_id']};"
                    f"normalization={frame['psd_normalization']};"
                    f"fft={frame['fft_size']};hop={frame['hop_size']};"
                    f"rate={frame['sample_rate_hz']};estimator=harmonic-comb-v1"
                ),
            },
            "confidence": None,
        })

    record = {
        "schema_version": SCHEMA_VERSION,
        "specialist_id": "tonal_harmonic",
        "specialist_version": SPECIALIST_VERSION,
        "analysis_id": analysis_id,
        "evidence": evidence,
    }
    return record
