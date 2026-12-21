"""Time-frequency interchannel cue diagnostics for controlled Spatial experiments.

Standard-library-only research measurements. These are stereo engineering proxies,
not HRTF-based binaural localization or perceptual source labels.
"""
from __future__ import annotations

import argparse
import json
import math
import wave
from pathlib import Path

SAMPLE_RATES_MIN = 8000
FRAME_SIZE = 512
HOP_SIZE = 256
PROBE_FREQUENCIES_HZ = (250.0, 500.0, 1000.0, 2000.0, 4000.0, 6000.0)
MIN_FRAME_RMS = 1.0 / 32768.0


def _read_stereo_pcm16(path: str | Path):
    with wave.open(str(path), "rb") as stream:
        channels = stream.getnchannels()
        width = stream.getsampwidth()
        rate = stream.getframerate()
        frames = stream.getnframes()
        if channels != 2 or width != 2:
            raise ValueError("expected stereo PCM16 WAV")
        raw = stream.readframes(frames)
    import struct
    values = struct.unpack("<" + "h" * (len(raw) // 2), raw)
    left = [values[i] / 32768.0 for i in range(0, len(values), 2)]
    right = [values[i] / 32768.0 for i in range(1, len(values), 2)]
    return rate, left, right


def _complex_probe(samples, start, rate, frequency, frame_size):
    """Hann-windowed direct DFT at one frequency; deterministic and bounded."""
    real = 0.0
    imag = 0.0
    for offset in range(frame_size):
        sample = samples[start + offset]
        window = 0.5 - 0.5 * math.cos(2.0 * math.pi * offset / (frame_size - 1))
        angle = 2.0 * math.pi * frequency * offset / rate
        value = sample * window
        real += value * math.cos(angle)
        imag -= value * math.sin(angle)
    return real, imag


def _frame_rms(samples, start, frame_size):
    return math.sqrt(sum(samples[start + i] ** 2 for i in range(frame_size)) / frame_size)


def extract_time_frequency_cues(
    audio_path: str | Path,
    frame_size: int = FRAME_SIZE,
    hop_size: int = HOP_SIZE,
    probe_frequencies_hz=PROBE_FREQUENCIES_HZ,
) -> dict:
    """Return per-frame/per-frequency ILD and IPD plus frequency-level coherence."""
    if frame_size < 128 or frame_size > 4096 or frame_size & (frame_size - 1):
        raise ValueError("frame_size must be a power of two in [128, 4096]")
    if hop_size < 1 or hop_size > frame_size:
        raise ValueError("hop_size must be in [1, frame_size]")
    rate, left, right = _read_stereo_pcm16(audio_path)
    if rate < SAMPLE_RATES_MIN:
        raise ValueError("sample rate must be at least 8000 Hz")
    frequencies = tuple(float(x) for x in probe_frequencies_hz)
    if not frequencies or any(x <= 0 or x >= rate / 2 for x in frequencies):
        raise ValueError("probe frequencies must be strictly between 0 and Nyquist")
    rows = []
    cross_by_frequency = {f: [0.0, 0.0] for f in frequencies}
    left_energy = {f: 0.0 for f in frequencies}
    right_energy = {f: 0.0 for f in frequencies}
    valid_frames = 0
    frame_count = 0
    for start in range(0, len(left) - frame_size + 1, hop_size):
        frame_count += 1
        l_rms = _frame_rms(left, start, frame_size)
        r_rms = _frame_rms(right, start, frame_size)
        valid = max(l_rms, r_rms) >= MIN_FRAME_RMS
        frame = {"start_s": start / rate, "valid": valid, "cues": []}
        if valid:
            valid_frames += 1
            for frequency in frequencies:
                lr, li = _complex_probe(left, start, rate, frequency, frame_size)
                rr, ri = _complex_probe(right, start, rate, frequency, frame_size)
                le = lr * lr + li * li
                re = rr * rr + ri * ri
                # L * conjugate(R)
                cr = lr * rr + li * ri
                ci = li * rr - lr * ri
                floor = 1e-20
                ild = 10.0 * math.log10((le + floor) / (re + floor))
                phase = math.atan2(ci, cr) if le > floor and re > floor else None
                cross_by_frequency[frequency][0] += cr
                cross_by_frequency[frequency][1] += ci
                left_energy[frequency] += le
                right_energy[frequency] += re
                frame["cues"].append({
                    "frequency_hz": frequency,
                    "ild_db_left_over_right": ild,
                    "ipd_rad": phase,
                    "support_energy": le + re,
                })
        rows.append(frame)
    coherence = {}
    for frequency in frequencies:
        cr, ci = cross_by_frequency[frequency]
        denom = math.sqrt(left_energy[frequency] * right_energy[frequency])
        coherence[str(frequency)] = min(1.0, math.hypot(cr, ci) / denom) if denom > 1e-20 else None
    return {
        "schema_version": "0.1.0",
        "sample_rate_hz": rate,
        "frame_size": frame_size,
        "hop_size": hop_size,
        "probe_frequencies_hz": list(frequencies),
        "frame_count": frame_count,
        "valid_frame_count": valid_frames,
        "valid_frame_fraction": valid_frames / frame_count if frame_count else 0.0,
        "frames": rows,
        "interframe_cross_spectral_coherence_by_frequency": coherence,
        "semantics": (
            "engineering diagnostics from stereo PCM; phase is circular radians; "
            "coherence aggregates cross-spectral consistency over valid frames; "
            "not HRTF binaural cues, source identities, perceptual labels, or confidence"
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    report = extract_time_frequency_cues(args.audio)
    Path(args.report).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                                 encoding="utf-8")
    summary = {key: value for key, value in report.items() if key != "frames"}
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
