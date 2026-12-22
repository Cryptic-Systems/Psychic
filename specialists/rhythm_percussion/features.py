"""Research-only rhythm/percussion signal descriptors.

No instrument identity, perceptual class, beat grid, or BPM claim is made.
Features are derived from a mono waveform and must be treated as diagnostic
measurements until validated against reviewed human labels.
"""
from __future__ import annotations

import math
from typing import Iterable, Mapping

SCHEMA_VERSION = "rhythm-percussion-features-0.2.0"


def _finite(value: object) -> bool:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def _spectral_profile(frame: list[float], sample_rate_hz: float) -> list[float]:
    """Return a compact, Hann-windowed Goertzel magnitude profile.

    This is a sparse diagnostic spectrum, not a pitch or instrument analysis.
    Frequencies are logarithmically spaced to retain coarse low/mid/high evidence.
    """
    size = len(frame)
    upper = min(8000.0, sample_rate_hz * 0.45)
    if upper <= 60.0:
        frequencies = [upper * (index + 1) / 12.0 for index in range(12)]
    else:
        ratio = (upper / 60.0) ** (1.0 / 11.0)
        frequencies = [60.0 * ratio ** index for index in range(12)]
    windowed = []
    for index, sample in enumerate(frame):
        window = 0.5 - 0.5 * math.cos(2.0 * math.pi * index / max(1, size - 1))
        windowed.append((sample - sum(frame) / size) * window)
    profile = []
    for frequency in frequencies:
        omega = 2.0 * math.pi * frequency / sample_rate_hz
        coefficient = 2.0 * math.cos(omega)
        q1 = 0.0
        q2 = 0.0
        for sample in windowed:
            q0 = sample + coefficient * q1 - q2
            q2, q1 = q1, q0
        power = max(0.0, q1 * q1 + q2 * q2 - coefficient * q1 * q2)
        profile.append(math.sqrt(power))
    total = sum(profile)
    if total <= 1.0e-15:
        return [0.0] * len(profile)
    return [value / total for value in profile]


def extract_rhythm_features(
    samples: Iterable[float],
    sample_rate_hz: float,
    frame_size: int = 1024,
    hop_size: int = 256,
) -> Mapping[str, object]:
    """Extract bounded envelope/onset diagnostics from mono floating samples.

    The iterable is materialized once outside any real-time audio callback.
    Returns explicit abstention status for inadequate support or silence.
    """
    if not _finite(sample_rate_hz) or sample_rate_hz <= 0:
        raise ValueError("sample_rate_hz must be finite and positive")
    if not isinstance(frame_size, int) or isinstance(frame_size, bool) or frame_size < 64:
        raise ValueError("frame_size must be an integer >= 64")
    if not isinstance(hop_size, int) or isinstance(hop_size, bool) or hop_size < 1 or hop_size > frame_size:
        raise ValueError("hop_size must be an integer in [1, frame_size]")

    audio = []
    for sample in samples:
        if not _finite(sample):
            raise ValueError("samples must contain only finite numbers")
        audio.append(float(sample))
    if len(audio) < frame_size * 4:
        return _abstention("insufficient_support", len(audio), sample_rate_hz)

    rms = []
    for start in range(0, len(audio) - frame_size + 1, hop_size):
        frame = audio[start:start + frame_size]
        mean = sum(frame) / frame_size
        energy = sum((value - mean) ** 2 for value in frame) / frame_size
        rms.append(math.sqrt(max(0.0, energy)))

    # Sparse spectral-flux evidence complements the RMS envelope. Normalizing
    # each profile reduces sensitivity to smooth broadband gain modulation.
    spectral_profiles = []
    for start in range(0, len(audio) - frame_size + 1, hop_size):
        spectral_profiles.append(_spectral_profile(audio[start:start + frame_size], sample_rate_hz))
    spectral_flux = [0.0]
    for previous, current in zip(spectral_profiles, spectral_profiles[1:]):
        spectral_flux.append(sum(max(0.0, right - left)
                                  for left, right in zip(previous, current)))
    spectral_flux_peak = max(spectral_flux, default=0.0)
    if spectral_flux_peak > 1.0e-12:
        normalized_flux = [value / spectral_flux_peak for value in spectral_flux]
        flux_events = []
        last_flux_event = -refractory if 'refractory' in locals() else -max(1, int(round(0.080 * sample_rate_hz / hop_size)))
        flux_refractory = max(1, int(round(0.080 * sample_rate_hz / hop_size)))
        for index in range(1, len(normalized_flux) - 1):
            if (normalized_flux[index] >= 0.20 and
                    normalized_flux[index] >= normalized_flux[index - 1] and
                    normalized_flux[index] > normalized_flux[index + 1] and
                    index - last_flux_event >= flux_refractory):
                flux_events.append(index)
                last_flux_event = index
    else:
        flux_events = []

    peak_rms = max(rms, default=0.0)
    if not math.isfinite(peak_rms) or peak_rms <= 1.0e-12:
        return _abstention("silence_or_below_floor", len(audio), sample_rate_hz, len(rms))

    # Positive envelope change is a deliberately coarse onset-strength proxy.
    onset = [0.0]
    for previous, current in zip(rms, rms[1:]):
        onset.append(max(0.0, current - previous))
    onset_peak = max(onset, default=0.0)
    if onset_peak <= 1.0e-12:
        return _abstention("no_envelope_onsets", len(audio), sample_rate_hz, len(rms))

    normalized = [value / onset_peak for value in onset]
    active_threshold = 0.20
    refractory = max(1, int(round(0.080 * sample_rate_hz / hop_size)))
    events = []
    last_event = -refractory
    for index in range(1, len(normalized) - 1):
        if (normalized[index] >= active_threshold and
                normalized[index] >= normalized[index - 1] and
                normalized[index] > normalized[index + 1] and
                index - last_event >= refractory):
            events.append(index)
            last_event = index

    frame_rate = sample_rate_hz / hop_size
    duration_seconds = len(audio) / sample_rate_hz
    onset_density_hz = len(events) / duration_seconds if duration_seconds > 0 else 0.0

    # Normalized autocorrelation of the onset envelope over a broad pulse range.
    min_lag = max(1, int(math.ceil(frame_rate / 4.0)))
    max_lag = min(len(normalized) - 2, int(math.floor(frame_rate / 0.5)))
    best_strength = 0.0
    best_lag = None
    if max_lag >= min_lag:
        centered = [value - sum(normalized) / len(normalized) for value in normalized]
        denominator = sum(value * value for value in centered)
        if denominator > 1.0e-15:
            for lag in range(min_lag, max_lag + 1):
                numerator = sum(centered[i] * centered[i - lag]
                                 for i in range(lag, len(centered)))
                strength = numerator / denominator
                if strength > best_strength:
                    best_strength = strength
                    best_lag = lag

    pulse_rate_hz = frame_rate / best_lag if best_lag is not None else None
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "valid",
        "abstention_reason": None,
        "support": {
            "sample_count": len(audio),
            "frame_count": len(rms),
            "coverage": min(1.0, len(rms) * hop_size / len(audio)),
            "duration_seconds": duration_seconds,
        },
        "features": {
            "rhythm_percussion.onset_density_hz": onset_density_hz,
            "rhythm_percussion.onset_strength_peak": onset_peak,
            "rhythm_percussion.envelope_rms_cv": (
                math.sqrt(sum((value - sum(rms) / len(rms)) ** 2 for value in rms) / len(rms)) /
                max(sum(rms) / len(rms), 1.0e-12)
            ),
            "rhythm_percussion.pulse_periodicity": max(0.0, min(1.0, best_strength)),
            "rhythm_percussion.pulse_rate_hz": pulse_rate_hz,
            "rhythm_percussion.detected_envelope_events": len(events),
            "rhythm_percussion.spectral_flux_peak": spectral_flux_peak,
            "rhythm_percussion.spectral_flux_onset_density_hz": len(flux_events) / duration_seconds if duration_seconds > 0 else 0.0,
            "rhythm_percussion.detected_spectral_events": len(flux_events),
        },
        "measurement_notes": [
            "Onset density and periodicity are mono-envelope proxies, not beat tracking.",
            "No kick, snare, instrument, genre, or perceptual dominance label is inferred.",
            "Thresholds are fixed engineering diagnostics, not calibrated perceptual thresholds.",
            "Spectral flux uses a sparse normalized Goertzel profile; it is not a full-resolution onset detector.",
        ],
    }


def _abstention(reason: str, sample_count: int, sample_rate_hz: float,
                frame_count: int = 0) -> Mapping[str, object]:
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "abstained",
        "abstention_reason": reason,
        "support": {
            "sample_count": sample_count,
            "frame_count": frame_count,
            "coverage": 0.0,
            "duration_seconds": sample_count / sample_rate_hz,
        },
        "features": None,
        "measurement_notes": ["No rhythm/percussion class or pulse estimate is emitted."],
    }


def to_shared_evidence_record(
    result: Mapping[str, object],
    analysis_id: str,
    specialist_version: str = SCHEMA_VERSION,
) -> Mapping[str, object]:
    """Adapt diagnostic output to the shared typed evidence envelope.

    This is serialization only: it does not promote measurements to labels or
    calibrated confidence. The resulting record is validated before return.
    """
    from specialists.shared.evidence_contract import (
        SCHEMA_VERSION as SHARED_SCHEMA_VERSION,
        validate_evidence_record,
    )

    if not isinstance(analysis_id, str) or not analysis_id.strip():
        raise ValueError("analysis_id must be a non-empty string")
    if not isinstance(specialist_version, str) or not specialist_version.strip():
        raise ValueError("specialist_version must be a non-empty string")
    if result.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported Rhythm feature schema")

    support = result.get("support")
    if not isinstance(support, Mapping):
        raise ValueError("Rhythm result is missing support metadata")
    observations = support.get("frame_count", 0)
    coverage = support.get("coverage", 0.0)
    if not isinstance(observations, int) or isinstance(observations, bool) or observations < 0:
        raise ValueError("invalid Rhythm frame support")
    if not _finite(coverage) or not 0.0 <= coverage <= 1.0:
        raise ValueError("invalid Rhythm support coverage")

    base = {
        "schema_version": SHARED_SCHEMA_VERSION,
        "specialist_id": "rhythm_percussion",
        "specialist_version": specialist_version,
        "analysis_id": analysis_id,
    }
    if result.get("status") != "valid":
        evidence = [{
            "evidence_id": analysis_id + ":availability",
            "name": "rhythm_percussion.measurement_availability",
            "value": None,
            "unit": "availability",
            "status": "abstained",
            "time_scope": {"kind": "track"},
            "support": {"observations": 0, "coverage": 0.0},
            "provenance": {"origin": "measured"},
        }]
    else:
        values = result.get("features")
        if not isinstance(values, Mapping):
            raise ValueError("valid Rhythm result is missing features")
        units = {
            "rhythm_percussion.onset_density_hz": "events_per_second",
            "rhythm_percussion.onset_strength_peak": "rms_amplitude_change",
            "rhythm_percussion.envelope_rms_cv": "ratio",
            "rhythm_percussion.pulse_periodicity": "normalized_autocorrelation",
            "rhythm_percussion.pulse_rate_hz": "cycles_per_second",
            "rhythm_percussion.detected_envelope_events": "events",
            "rhythm_percussion.spectral_flux_peak": "normalized_spectral_flux",
            "rhythm_percussion.spectral_flux_onset_density_hz": "events_per_second",
            "rhythm_percussion.detected_spectral_events": "events",
        }
        evidence = []
        for name, unit in units.items():
            value = values.get(name)
            status = "valid" if _finite(value) else "insufficient_support"
            evidence.append({
                "evidence_id": analysis_id + ":" + name.rsplit(".", 1)[-1],
                "name": name,
                "value": float(value) if status == "valid" else None,
                "unit": unit,
                "status": status,
                "time_scope": {"kind": "track"},
                "support": {
                    "observations": observations if status == "valid" else 0,
                    "coverage": coverage if status == "valid" else 0.0,
                },
                "provenance": {"origin": "measured"},
            })
    record = {**base, "evidence": evidence}
    validate_evidence_record(record)
    return record
