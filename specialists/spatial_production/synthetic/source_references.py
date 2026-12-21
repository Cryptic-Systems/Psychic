"""Export deterministic per-source stereo references for synthetic scenes.

References are dry, pre-width, pre-reverb spatialized source tracks. They are
not isolated stems from a real recording and are never written into the repo.
"""
from __future__ import annotations

import json
import math
import random
import struct
import wave
from pathlib import Path

try:
    from .generator import SceneConfig, _source, _validate, source_frequency_hz
except ImportError:
    from generator import SceneConfig, _source, _validate, source_frequency_hz


def render_source_references(config: SceneConfig, output_dir: str | Path) -> dict:
    """Write one stereo PCM16 reference per source with its configured gain.

    Per-source level offsets are applied before a shared final peak scale.
    Each reference preserves the source's configured pan trajectory. References
    are before the mix-bus width and reverb stages, so they sum to the dry
    spatialized mix (within PCM quantization), not to the final effected mix.
    """
    _validate(config)
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    n = int(round(config.duration_s * config.sample_rate))
    source_seed = config.seed if config.source_seed is None else config.source_seed
    rng = random.Random(source_seed)
    base_frequency = 180.0 + rng.uniform(-15.0, 15.0)
    source_gain = 10 ** (config.source_level_db / 20.0)
    tracks: list[tuple[list[float], list[float]]] = []
    sum_l = [0.0] * n
    sum_r = [0.0] * n

    for sid in range(config.source_count):
        source_rng = random.Random(source_seed + 1009 * (sid + 1))
        phase = source_rng.uniform(-math.pi, math.pi)
        freq = source_frequency_hz(config, base_frequency, sid)
        kind = config.source_kinds[sid] if config.source_kinds else "harmonic"
        mono = [_source(i, config.sample_rate, config.duration_s, freq, phase,
                        source_rng, kind) for i in range(n)]
        per_source_gain = source_gain * 10 ** (
            (config.source_level_offsets_db[sid]
             if config.source_level_offsets_db else 0.0) / 20.0
        )
        left, right = [0.0] * n, [0.0] * n
        low_state = 0.0
        alpha = 1.0 - math.exp(-2.0 * math.pi * config.frequency_pan_crossover_hz / config.sample_rate)
        base_pan = config.placement_pan + (
            config.source_pan_offsets[sid] if config.source_pan_offsets else 0.0)
        movement = (config.source_movement_extents[sid]
                    if config.source_movement_extents else config.movement_extent)
        for i, sample in enumerate(mono):
            t = i / config.sample_rate
            pan = max(-1.0, min(1.0, base_pan + movement * math.sin(
                2 * math.pi * config.movement_cycles * t / config.duration_s)))
            if config.source_pan_low_offsets:
                low_state += alpha * (sample - low_state)
                high_component = sample - low_state
                low_pan = max(-1.0, min(1.0, pan + config.source_pan_low_offsets[sid]))
                high_pan = max(-1.0, min(1.0, pan + config.source_pan_high_offsets[sid]))
                low_angle = (low_pan + 1.0) * math.pi / 4.0
                high_angle = (high_pan + 1.0) * math.pi / 4.0
                left[i] = per_source_gain * (low_state * math.cos(low_angle) + high_component * math.cos(high_angle))
                right[i] = per_source_gain * (low_state * math.sin(low_angle) + high_component * math.sin(high_angle))
            else:
                angle = (pan + 1.0) * math.pi / 4.0
                left[i] = sample * per_source_gain * math.cos(angle)
                right[i] = sample * per_source_gain * math.sin(angle)
            sum_l[i] += left[i]
            sum_r[i] += right[i]
        tracks.append((left, right))

    peak = max(1e-12, max(max(map(abs, sum_l)), max(map(abs, sum_r))))
    scale = min(0.98 / peak, 1.0)
    files = []
    for sid, (left, right) in enumerate(tracks):
        name = f"source_{sid:02d}.wav"
        path = root / name
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(config.sample_rate)
            frames = bytearray()
            for l, r in zip(left, right):
                frames.extend(struct.pack("<hh",
                    int(max(-1.0, min(1.0, l * scale)) * 32767),
                    int(max(-1.0, min(1.0, r * scale)) * 32767)))
            wf.writeframes(frames)
        files.append({
            "source_index": sid,
            "file": name,
            "source_level_offset_db": (config.source_level_offsets_db[sid]
                                       if config.source_level_offsets_db else 0.0),
            "recipe": config.source_kinds[sid] if config.source_kinds else "harmonic",
            "pan_offset": config.source_pan_offsets[sid] if config.source_pan_offsets else 0.0,
            "movement_extent": (config.source_movement_extents[sid]
                                if config.source_movement_extents else config.movement_extent),
            "frequency_hz": source_frequency_hz(config, base_frequency, sid)
        })

    manifest = {
        "schema_version": 3,
        "reference_semantics": "dry pre-width and pre-reverb spatialized source references",
        "sum_semantics": "references sum to the dry spatialized mixture within PCM quantization",
        "frequency_dependent_pan_semantics": "one-pole low/high two-band synthetic panning when configured; not perceptual ground truth",
        "sample_rate_hz": config.sample_rate,
        "frames": n,
        "shared_linear_gain": scale,
        "sources": files,
        "limitations": [
            "references describe synthetic generator sources, not human perceptual objects",
            "references omit mix-bus width and reverb processing",
            "reference availability does not itself establish perceptual separability"
        ]
    }
    (root / "references.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
