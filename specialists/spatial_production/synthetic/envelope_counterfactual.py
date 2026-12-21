"""Paired envelope counterfactuals for spatial measurement-support diagnostics.

Each counterfactual applies the same scalar gain to left and right samples of
one already-rendered scene. The source recipe, movement trajectory, stereo
image, and underlying samples are therefore paired; only temporal amplitude
support changes. This is an engineering stress test, not perceptual evidence.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import struct
import wave
from pathlib import Path

try:
    from .generator import SceneConfig, render_scene
    from .measurement_quality import summarize_measurement_quality
    from .dsp_measurements import measure_stereo
    from .feature_extraction import extract_audio_features
except ImportError:
    from generator import SceneConfig, render_scene
    from measurement_quality import summarize_measurement_quality
    from dsp_measurements import measure_stereo
    from feature_extraction import extract_audio_features

PROFILES = ("flat", "mild_decay", "moderate_decay", "front_decay", "strong_decay", "late_ramp")
SOURCE_KINDS = ("harmonic", "noise", "percussive")


def _gain(profile: str, t_fraction: float) -> float:
    t = min(1.0, max(0.0, t_fraction))
    if profile == "flat":
        return 1.0
    decay_rates = {
        "mild_decay": 1.5,
        "moderate_decay": 3.0,
        "front_decay": 6.0,
        "strong_decay": 9.0,
    }
    if profile in decay_rates:
        return math.exp(-decay_rates[profile] * t)
    if profile == "late_ramp":
        return min(1.0, t / 0.35)
    raise ValueError(f"unknown envelope profile: {profile}")


def apply_envelope_counterfactual(source: str | Path, destination: str | Path,
                                  profile: str) -> None:
    """Apply a shared stereo gain envelope without changing instantaneous ILD."""
    if profile not in PROFILES:
        raise ValueError(f"profile must be one of {PROFILES}")
    with wave.open(str(source), "rb") as reader:
        channels = reader.getnchannels()
        width = reader.getsampwidth()
        rate = reader.getframerate()
        frames = reader.getnframes()
        payload = reader.readframes(frames)
    if channels != 2 or width != 2 or not frames:
        raise ValueError("expected non-empty stereo PCM16 WAV")
    samples = struct.unpack("<" + "h" * (frames * 2), payload)
    output = bytearray()
    denominator = max(1, frames - 1)
    for index in range(frames):
        gain = _gain(profile, index / denominator)
        left = int(round(samples[2 * index] * gain))
        right = int(round(samples[2 * index + 1] * gain))
        output.extend(struct.pack("<hh", max(-32768, min(32767, left)),
                                  max(-32768, min(32767, right))))
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), "wb") as writer:
        writer.setnchannels(2)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(bytes(output))


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    return (ordered[middle] if len(ordered) % 2
            else (ordered[middle - 1] + ordered[middle]) / 2.0)


def run_counterfactual(output_dir: str | Path, scenes_per_kind: int = 24,
                       seed: int = 41021) -> dict:
    if not isinstance(scenes_per_kind, int) or scenes_per_kind < 4:
        raise ValueError("scenes_per_kind must be an integer >= 4")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    paired: dict[str, dict[str, list[dict]]] = {
        kind: {profile: [] for profile in PROFILES} for kind in SOURCE_KINDS
    }

    for kind_index, kind in enumerate(SOURCE_KINDS):
        for index in range(scenes_per_kind):
            scene_seed = seed + kind_index * 100_000 + index
            movement = round(rng.uniform(0.04, 0.22), 6)
            config = SceneConfig(
                seed=scene_seed, source_seed=scene_seed,
                sample_rate=12000, duration_s=2.0, source_count=1,
                placement_pan=0.0, movement_extent=movement,
                movement_cycles=1.0, stereo_width=0.0,
                reverb_decay_s=0.0, source_level_db=-6.0,
                source_kinds=(kind,),
            )
            base = root / f"{kind}-{index:04d}-base.wav"
            render_scene(config, base)
            for profile in PROFILES:
                path = root / f"{kind}-{index:04d}-{profile}.wav"
                if profile == "flat":
                    apply_envelope_counterfactual(base, path, "flat")
                else:
                    apply_envelope_counterfactual(base, path, profile)
                measured = measure_stereo(path)
                quality = summarize_measurement_quality(measured)
                features = extract_audio_features(path)["features"]
                paired[kind][profile].append({
                    "movement_setting": movement,
                    "valid_window_fraction": quality["valid_window_fraction"],
                    "valid_trajectory_span_fraction": quality["valid_trajectory_span_fraction"],
                    "rms_range_db": quality["valid_window_rms_p95_p05_range_db"],
                    "pan_position_std": features["pan_position_std"],
                    "pan_position_p90_p10_range": features["pan_position_p90_p10_range"],
                    "pan_total_variation": features["pan_total_variation"],
                })

    summaries = {}
    for kind in SOURCE_KINDS:
        flat = paired[kind]["flat"]
        summaries[kind] = {}
        for profile in PROFILES:
            rows = paired[kind][profile]
            summaries[kind][profile] = {
                "paired_scene_count": len(rows),
                "median_valid_window_fraction": _median(
                    [r["valid_window_fraction"] for r in rows]),
                "median_valid_trajectory_span_fraction": _median(
                    [r["valid_trajectory_span_fraction"] for r in rows]),
                "median_rms_range_db": _median(
                    [r["rms_range_db"] for r in rows if r["rms_range_db"] is not None]),
                "median_pan_position_std": _median(
                    [r["pan_position_std"] for r in rows]),
                "median_abs_pan_std_change_vs_flat": _median([
                    abs(r["pan_position_std"] - b["pan_position_std"])
                    for r, b in zip(rows, flat)]),
                "median_abs_pan_range_change_vs_flat": _median([
                    abs(r["pan_position_p90_p10_range"] - b["pan_position_p90_p10_range"])
                    for r, b in zip(rows, flat)]),
                "median_abs_pan_tv_change_vs_flat": _median([
                    abs(r["pan_total_variation"] - b["pan_total_variation"])
                    for r, b in zip(rows, flat)]),
            }

    return {
        "schema_version": 1,
        "experiment": "spatial_paired_envelope_counterfactual",
        "seed": seed,
        "scenes_per_source_kind": scenes_per_kind,
        "source_kinds": list(SOURCE_KINDS),
        "profiles": list(PROFILES),
        "paired_design": (
            "Each profile is applied to the exact same rendered stereo scene. "
            "The scalar gain is shared by left and right channels at each sample; "
            "source recipe, construction movement, pan path, and underlying waveform "
            "are held fixed within each scene."
        ),
        "profile_definitions": {
            "flat": "constant gain 1",
            "mild_decay": "exp(-1.5*t/duration), peak-normalized at scene start",
            "moderate_decay": "exp(-3*t/duration), peak-normalized at scene start",
            "front_decay": "exp(-6*t/duration), peak-normalized at scene start",
            "strong_decay": "exp(-9*t/duration), peak-normalized at scene start",
            "late_ramp": "linear rise to unity over first 35% of scene",
        },
        "decay_dose_order": [
            {"profile": "mild_decay", "exponent": 1.5},
            {"profile": "moderate_decay", "exponent": 3.0},
            {"profile": "front_decay", "exponent": 6.0},
            {"profile": "strong_decay", "exponent": 9.0},
        ],
        "summaries": summaries,
        "audio_retention": "runtime-only; report contains aggregate metadata only",
        "quality_thresholds_calibrated": False,
        "quality_metrics_are_model_inputs": False,
        "scope": (
            "controlled synthetic measurement-support stress test; no model fitting, "
            "no perceptual labels, no calibrated confidence, and no real-recording claim"
        ),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--scenes-per-kind", type=int, default=24)
    parser.add_argument("--seed", type=int, default=41021)
    parser.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    report = run_counterfactual(args.output_dir, args.scenes_per_kind, args.seed)
    destination = Path(args.report)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
