"""Deterministic, original synthetic stereo-scene generator.

Pure Python standard library only. Generated WAVs are runtime artifacts; never commit them.
Construction parameters are ground truth, not perceptual labels.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import struct
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

GENERATOR_VERSION = "0.7.0"


@dataclass(frozen=True)
class SceneConfig:
    seed: int = 7
    sample_rate: int = 24000
    duration_s: float = 3.0
    source_count: int = 2
    placement_pan: float = 0.0
    movement_extent: float = 0.0
    movement_cycles: float = 1.0
    stereo_width: float = 0.0
    direct_to_reverb_db: float = 18.0
    reverb_decay_s: float = 0.0
    source_spacing_hz: float = 170.0
    source_level_db: float = -6.0
    source_level_offsets_db: tuple[float, ...] = ()
    source_pan_offsets: tuple[float, ...] = ()
    source_movement_extents: tuple[float, ...] = ()
    source_kinds: tuple[str, ...] = ()
    source_frequency_offsets_hz: tuple[float, ...] = ()
    source_pan_low_offsets: tuple[float, ...] = ()
    source_pan_high_offsets: tuple[float, ...] = ()
    source_envelope_modulation_depths: tuple[float, ...] = ()
    source_envelope_modulation_rates_hz: tuple[float, ...] = ()
    source_envelope_modulation_phases_rad: tuple[float, ...] = ()
    frequency_pan_crossover_hz: float = 700.0
    source_seed: int | None = None
    source_waveform_group_ids: tuple[int, ...] = ()
    source_waveform_correlation: tuple[float, ...] = ()


def _validate(c: SceneConfig) -> None:
    if c.sample_rate < 8000 or c.sample_rate > 192000:
        raise ValueError("sample_rate must be between 8000 and 192000")
    if not 0.1 <= c.duration_s <= 30:
        raise ValueError("duration_s must be between 0.1 and 30")
    if not 1 <= c.source_count <= 8:
        raise ValueError("source_count must be between 1 and 8")
    if not -1 <= c.placement_pan <= 1:
        raise ValueError("placement_pan must be in [-1, 1]")
    for name, values in (
        ("source_level_offsets_db", c.source_level_offsets_db),
        ("source_pan_offsets", c.source_pan_offsets),
        ("source_movement_extents", c.source_movement_extents),
        ("source_kinds", c.source_kinds),
        ("source_frequency_offsets_hz", c.source_frequency_offsets_hz),
        ("source_pan_low_offsets", c.source_pan_low_offsets),
        ("source_pan_high_offsets", c.source_pan_high_offsets),
        ("source_envelope_modulation_depths", c.source_envelope_modulation_depths),
        ("source_envelope_modulation_rates_hz", c.source_envelope_modulation_rates_hz),
        ("source_envelope_modulation_phases_rad", c.source_envelope_modulation_phases_rad),
        ("source_waveform_group_ids", c.source_waveform_group_ids),
        ("source_waveform_correlation", c.source_waveform_correlation),
    ):
        if values and len(values) != c.source_count:
            raise ValueError(f"{name} must be empty or match source_count")
    modulation_controls = (c.source_envelope_modulation_depths,
                           c.source_envelope_modulation_rates_hz,
                           c.source_envelope_modulation_phases_rad)
    if any(bool(values) for values in modulation_controls) and not all(bool(values) for values in modulation_controls):
        raise ValueError("source envelope modulation depth, rate, and phase must be provided together")
    if bool(c.source_pan_low_offsets) != bool(c.source_pan_high_offsets):
        raise ValueError("source_pan_low_offsets and source_pan_high_offsets must be set together")
    if any(not isinstance(x, int) or x < 0 for x in c.source_waveform_group_ids):
        raise ValueError("source_waveform_group_ids must contain non-negative integers")
    if any(not 0.0 <= x <= 1.0 for x in c.source_waveform_correlation):
        raise ValueError("source_waveform_correlation values must be in [0, 1]")
    if c.source_waveform_correlation and not c.source_waveform_group_ids:
        raise ValueError("source_waveform_correlation requires source_waveform_group_ids")
    if any(not 0.0 <= x <= 0.95 for x in c.source_envelope_modulation_depths):
        raise ValueError("source envelope modulation depths must be in [0, 0.95]")
    if any(not 0.0 <= x <= 20.0 for x in c.source_envelope_modulation_rates_hz):
        raise ValueError("source envelope modulation rates must be in [0, 20] Hz")
    if any(not -2.0 * math.pi <= x <= 2.0 * math.pi for x in c.source_envelope_modulation_phases_rad):
        raise ValueError("source envelope modulation phases must be in [-2pi, 2pi]")
    if any(not -1 <= x <= 1 for x in c.source_pan_low_offsets + c.source_pan_high_offsets):
        raise ValueError("frequency-dependent source pan offsets must be in [-1, 1]")
    if not 40.0 <= c.frequency_pan_crossover_hz <= min(8000.0, c.sample_rate * 0.45):
        raise ValueError("frequency_pan_crossover_hz must be between 40 Hz and the lower of 8000 Hz or 45% of sample rate")
    if any(not -60.0 <= x <= 24.0 for x in c.source_level_offsets_db):
        raise ValueError("source_level_offsets_db values must be in [-60, 24] dB")
    if any(not -1 <= x <= 1 for x in c.source_pan_offsets):
        raise ValueError("each source pan offset must be in [-1, 1]")
    if any(not 0 <= x <= 1 for x in c.source_movement_extents):
        raise ValueError("each source movement extent must be in [0, 1]")
    if c.source_kinds and any(x not in {"harmonic", "percussive", "noise"} for x in c.source_kinds):
        raise ValueError("source_kinds must use harmonic, percussive, or noise")
    if any(not -2000 <= x <= 2000 for x in c.source_frequency_offsets_hz):
        raise ValueError("source_frequency_offsets_hz values must be in [-2000, 2000]")
    if not 0 <= c.movement_extent <= 1:
        raise ValueError("movement_extent must be in [0, 1]")
    if c.movement_cycles < 0:
        raise ValueError("movement_cycles cannot be negative")
    if not 0 <= c.stereo_width <= 1:
        raise ValueError("stereo_width must be in [0, 1]")
    if not 0 <= c.reverb_decay_s <= 4:
        raise ValueError("reverb_decay_s must be in [0, 4]")
    if not 20 <= c.source_spacing_hz <= 2000:
        raise ValueError("source_spacing_hz must be in [20, 2000]")
    source_seed = c.seed if c.source_seed is None else c.source_seed
    base_frequency = 180.0 + random.Random(source_seed).uniform(-15.0, 15.0)
    for sid in range(c.source_count):
        frequency = (base_frequency + c.source_frequency_offsets_hz[sid]
                     if c.source_frequency_offsets_hz
                     else base_frequency + sid * c.source_spacing_hz)
        if not 0.0 < frequency < c.sample_rate / 2.0:
            raise ValueError("each generated source fundamental must be above 0 Hz and below Nyquist")


def _source(sample_index: int, sample_rate: int, duration_s: float,
            frequency: float, phase: float, noise: random.Random,
            kind: str = "harmonic", shared_noise: random.Random | None = None,
            correlation: float = 0.0) -> float:
    t = sample_index / sample_rate
    envelope = min(1.0, t * 8.0) * min(1.0, max(0.0, (duration_s - t) * 2.0))
    def noise_sample() -> float:
        independent = noise.uniform(-1.0, 1.0)
        if shared_noise is None or correlation <= 0.0:
            return independent
        shared = shared_noise.uniform(-1.0, 1.0)
        return math.sqrt(correlation) * shared + math.sqrt(1.0 - correlation) * independent
    if kind == "harmonic":
        signal = (0.82 * (math.sin(2 * math.pi * frequency * t + phase)
                          + 0.28 * math.sin(2 * math.pi * frequency * 2.01 * t + phase * 0.7)))
        return envelope * (signal + 0.025 * noise_sample())
    if kind == "percussive":
        transient = math.exp(-t * 18.0) * noise_sample()
        body = math.sin(2 * math.pi * frequency * t + phase) * math.exp(-t * 5.0)
        return envelope * (0.62 * transient + 0.38 * body)
    modulation = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(2 * math.pi * 3.0 * t + phase))
    return envelope * modulation * noise_sample() * 0.7


def _reverb(signal: list[float], sample_rate: int, decay_s: float) -> list[float]:
    """Small deterministic feedback-delay network; not a physical room model."""
    if decay_s <= 0:
        return [0.0] * len(signal)
    delays = [max(1, int(sample_rate * x)) for x in (0.0297, 0.0371, 0.0411)]
    gains = [math.exp(-6.91 * d / (sample_rate * decay_s)) for d in delays]
    lines = [[0.0] * (d + 1) for d in delays]
    positions = [0, 0, 0]
    out = [0.0] * len(signal)
    for i, dry in enumerate(signal):
        taps = []
        for k, line in enumerate(lines):
            p = positions[k]
            tap = line[p]
            line[p] = dry * 0.22 + tap * gains[k]
            positions[k] = (p + 1) % len(line)
            taps.append(tap)
        out[i] = sum(taps) / 3.0
    return out


def source_frequency_hz(config: SceneConfig, base_frequency: float, source_id: int) -> float:
    if config.source_frequency_offsets_hz:
        return base_frequency + config.source_frequency_offsets_hz[source_id]
    return base_frequency + source_id * config.source_spacing_hz


def render_scene(config: SceneConfig, output_wav: str | Path) -> dict:
    """Render a stereo PCM16 WAV and a sidecar JSON construction manifest."""
    _validate(config)
    source_seed = config.seed if config.source_seed is None else config.source_seed
    rng = random.Random(source_seed)
    n = int(round(config.duration_s * config.sample_rate))
    mono_sources: list[list[float]] = []
    base_frequency = 180.0 + rng.uniform(-15.0, 15.0)

    for source_id in range(config.source_count):
        source_rng = random.Random(source_seed + 1009 * (source_id + 1))
        correlation = (config.source_waveform_correlation[source_id]
                       if config.source_waveform_correlation else 0.0)
        waveform_group = (config.source_waveform_group_ids[source_id]
                          if config.source_waveform_group_ids else source_id)
        shared_seed = source_seed + 1000003 + 7919 * (waveform_group + 1)
        shared_noise = random.Random(shared_seed) if correlation > 0.0 else None
        independent_phase = source_rng.uniform(-math.pi, math.pi)
        phase = (random.Random(shared_seed).uniform(-math.pi, math.pi)
                 if config.source_waveform_group_ids else independent_phase)
        freq = source_frequency_hz(config, base_frequency, source_id)
        kind = config.source_kinds[source_id] if config.source_kinds else "harmonic"
        mono_sources.append([
            _source(i, config.sample_rate, config.duration_s, freq, phase, source_rng,
                    kind, shared_noise, correlation)
            for i in range(n)
        ])

    left = [0.0] * n
    right = [0.0] * n
    source_gain = 10 ** (config.source_level_db / 20.0)
    for sid, src in enumerate(mono_sources):
        per_source_gain = source_gain * 10 ** (
            (config.source_level_offsets_db[sid] if config.source_level_offsets_db else 0.0) / 20.0
        )
        low_state = 0.0
        alpha = 1.0 - math.exp(-2.0 * math.pi * config.frequency_pan_crossover_hz / config.sample_rate)
        for i, sample in enumerate(src):
            t = i / config.sample_rate
            modulation_depth = (config.source_envelope_modulation_depths[sid]
                                if config.source_envelope_modulation_depths else 0.0)
            modulation_rate = (config.source_envelope_modulation_rates_hz[sid]
                               if config.source_envelope_modulation_rates_hz else 0.0)
            modulation_phase = (config.source_envelope_modulation_phases_rad[sid]
                                if config.source_envelope_modulation_phases_rad else 0.0)
            sample *= 1.0 + modulation_depth * math.sin(
                2.0 * math.pi * modulation_rate * t + modulation_phase)
            base_pan = config.placement_pan + (config.source_pan_offsets[sid] if config.source_pan_offsets else 0.0)
            movement = config.source_movement_extents[sid] if config.source_movement_extents else config.movement_extent
            pan = base_pan + movement * math.sin(
                2 * math.pi * config.movement_cycles * t / config.duration_s
            )
            pan = max(-1.0, min(1.0, pan))
            if config.source_pan_low_offsets:
                low_state += alpha * (sample - low_state)
                high_component = sample - low_state
                low_pan = max(-1.0, min(1.0, pan + config.source_pan_low_offsets[sid]))
                high_pan = max(-1.0, min(1.0, pan + config.source_pan_high_offsets[sid]))
                low_angle = (low_pan + 1.0) * math.pi / 4.0
                high_angle = (high_pan + 1.0) * math.pi / 4.0
                left[i] += per_source_gain * (low_state * math.cos(low_angle) + high_component * math.cos(high_angle))
                right[i] += per_source_gain * (low_state * math.sin(low_angle) + high_component * math.sin(high_angle))
            else:
                angle = (pan + 1.0) * math.pi / 4.0
                left[i] += sample * per_source_gain * math.cos(angle)
                right[i] += sample * per_source_gain * math.sin(angle)

    delay = max(1, int(config.sample_rate * 0.0007))
    widened_l, widened_r = left[:], right[:]
    for i in range(delay, n):
        side = 0.5 * (left[i] - right[i - delay])
        widened_l[i] += config.stereo_width * side
        widened_r[i] -= config.stereo_width * side

    mono_bus = [(a + b) * 0.5 for a, b in zip(widened_l, widened_r)]
    wet = _reverb(mono_bus, config.sample_rate, config.reverb_decay_s)
    wet_gain = 0.0 if config.reverb_decay_s == 0 else 10 ** (-config.direct_to_reverb_db / 20.0)
    peak = max(1e-12, max(abs(x) for x in widened_l + widened_r) +
               wet_gain * max((abs(x) for x in wet), default=0.0))
    scale = min(0.98 / peak, 1.0)

    output = Path(output_wav)
    output.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(config.sample_rate)
        frames = bytearray()
        for i in range(n):
            l = (widened_l[i] + wet_gain * wet[i]) * scale
            r = (widened_r[i] + wet_gain * wet[i]) * scale
            frames.extend(struct.pack("<hh",
                int(max(-1.0, min(1.0, l)) * 32767),
                int(max(-1.0, min(1.0, r)) * 32767)))
        wf.writeframes(frames)

    construction_truth = asdict(config)
    for key in ("source_level_offsets_db", "source_pan_offsets", "source_movement_extents", "source_kinds",
                "source_frequency_offsets_hz", "source_pan_low_offsets",
                "source_pan_high_offsets", "source_envelope_modulation_depths",
                "source_envelope_modulation_rates_hz", "source_envelope_modulation_phases_rad",
                "source_waveform_group_ids", "source_waveform_correlation"):
        construction_truth[key] = list(construction_truth[key])
    manifest = {
        "schema_version": 1,
        "generator": "psychic_spatial_scene",
        "generator_version": GENERATOR_VERSION,
        "seed": config.seed,
        "sample_format": "PCM_S16LE",
        "channels": 2,
        "sample_rate_hz": config.sample_rate,
        "frames": n,
        "duration_s": n / config.sample_rate,
        "construction_truth": construction_truth,
        "truth_semantics": "generation parameters only; not human perceptual labels",
        "limitations": [
            "synthetic reverb is a deterministic feedback-delay field, not a measured room",
            "width is a controlled delayed side component, not a universal width scale",
            "depth cue is direct-to-generated-reverb balance, not physical distance",
            "source_count is known mixture construction, not perceptual source separation",
            "source recipe types are procedural families, not recordings of real instruments",
            "frequency overlap controls are simplified harmonic-source probes, not a full masking model",
            "frequency-dependent panning is a one-pole two-band synthetic effect, not a measured production technique"
        ]
    }
    manifest_path = output.with_suffix(output.suffix + ".json")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")
    return manifest


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="spatial_scene.wav")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--duration", type=float, default=3.0)
    parser.add_argument("--sources", type=int, default=2)
    parser.add_argument("--pan", type=float, default=0.0)
    parser.add_argument("--movement", type=float, default=0.0)
    parser.add_argument("--width", type=float, default=0.0)
    parser.add_argument("--reverb-decay", type=float, default=0.0)
    parser.add_argument("--direct-to-reverb-db", type=float, default=18.0)
    args = parser.parse_args(argv)
    config = SceneConfig(seed=args.seed, duration_s=args.duration,
        source_count=args.sources, placement_pan=args.pan,
        movement_extent=args.movement, stereo_width=args.width,
        reverb_decay_s=args.reverb_decay,
        direct_to_reverb_db=args.direct_to_reverb_db)
    manifest = render_scene(config, args.output)
    print(json.dumps({"wav": str(Path(args.output)),
                      "manifest": str(Path(args.output).with_suffix(Path(args.output).suffix + ".json")),
                      "frames": manifest["frames"],
                      "generator_version": GENERATOR_VERSION}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
