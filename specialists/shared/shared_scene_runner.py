"""Shared-waveform integration smoke runner for independent specialists.

Renders one ephemeral procedural stereo WAV and hashes its exact PCM container
bytes. Rhythm and Spatial analyze it directly; optional host-side bridges route
the same bytes through the existing Bass classifier and a research-only Tonal
PSD diagnostic. Tonal bridge output is explicitly a DSP proxy, not production
or perceptual evidence. No fusion or training occurs here.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import struct
import tempfile
import wave
from pathlib import Path

from specialists.rhythm_percussion.features import (
    SCHEMA_VERSION as RHYTHM_VERSION,
    extract_rhythm_features,
    to_shared_evidence_record as rhythm_record,
)
from specialists.bass_character.evidence_adapter import (
    SPECIALIST_VERSION as BASS_ADAPTER_VERSION,
    to_shared_evidence_record as bass_record,
)
from specialists.tonal_harmonic.evidence_adapter import (
    SPECIALIST_VERSION as TONAL_ADAPTER_VERSION,
    to_shared_evidence_record as tonal_record,
)
from specialists.shared.scene_exchange import assemble_scene_exchange
from specialists.spatial_production.evidence_adapter import (
    SPECIALIST_VERSION as SPATIAL_ADAPTER_VERSION,
    to_shared_evidence_record as spatial_record,
)
from specialists.spatial_production.synthetic.feature_extraction import (
    FEATURE_SCHEMA_VERSION as SPATIAL_FEATURE_VERSION,
    extract_audio_features,
)
from specialists.spatial_production.synthetic.generator import (
    GENERATOR_VERSION,
    SceneConfig,
    render_scene,
)
from specialists.spatial_production.synthetic.dsp_measurements import measure_stereo


def _read_pcm16_mono(path: Path) -> tuple[int, list[float], int]:
    with wave.open(str(path), "rb") as stream:
        if stream.getcomptype() != "NONE" or stream.getsampwidth() != 2:
            raise ValueError("shared-scene runner requires uncompressed PCM16")
        channels = stream.getnchannels()
        if channels not in (1, 2):
            raise ValueError("shared-scene runner supports mono or stereo")
        rate = stream.getframerate()
        frames = stream.readframes(stream.getnframes())
    stride = channels * 2
    mono = []
    for offset in range(0, len(frames), stride):
        values = struct.unpack_from("<" + "h" * channels, frames, offset)
        mono.append(sum(values) / (32768.0 * channels))
    return rate, mono, channels


def run_shared_scene(seed: int = 731, split: str = "diagnostic",
                    bass_bridge_path: str | Path | None = None,
                    tonal_bridge_path: str | Path | None = None,
                    scene_config: SceneConfig | None = None) -> dict:
    """Run available specialists independently on one exact ephemeral WAV."""
    if split not in {"train", "validation", "test", "diagnostic"}:
        raise ValueError("invalid split")
    with tempfile.TemporaryDirectory(prefix="psychic-shared-scene-") as directory:
        wav_path = Path(directory) / "shared_scene.wav"
        config = scene_config or SceneConfig(
            seed=seed,
            sample_rate=24000,
            duration_s=10.0,
            source_count=2,
            source_kinds=("harmonic", "percussive"),
            source_pan_offsets=(-0.25, 0.25),
            movement_extent=0.18,
            movement_cycles=1.0,
            stereo_width=0.15,
        )
        if config.seed != seed:
            raise ValueError("scene_config.seed must match the runner seed")
        generated = render_scene(config, wav_path)
        audio_bytes = wav_path.read_bytes()
        digest = hashlib.sha256(audio_bytes).hexdigest()
        sample_rate, mono, channels = _read_pcm16_mono(wav_path)
        duration = generated["frames"] / sample_rate
        scene_id = "synthetic-" + digest[:16]
        analysis_id = "analysis-" + digest[:16]

        # Each specialist consumes only the shared WAV artifact: Rhythm receives
        # a deterministic mono downmix decoded from it; Spatial reads the WAV;
        # optional native bridges independently read the exact same WAV bytes.
        rhythm = extract_rhythm_features(mono, sample_rate)
        rhythm_evidence = rhythm_record(rhythm, analysis_id)

        spatial = extract_audio_features(wav_path)
        spatial_support = measure_stereo(wav_path, window_s=0.05)["pan_window_validity"]
        spatial_evidence = spatial_record(
            spatial,
            analysis_id,
            {
                "observations": spatial_support["total_windows"],
                "coverage": (
                    spatial_support["valid_windows"] / spatial_support["total_windows"]
                    if spatial_support["total_windows"] else 0.0
                ),
                "reference": (
                    "spatial-feature-extractor-" + SPATIAL_FEATURE_VERSION
                    + "; generator-" + GENERATOR_VERSION
                ),
            },
        )

        manifest = {
            "scene_id": scene_id,
            "analysis_id": analysis_id,
            "audio_sha256": digest,
            "sample_rate_hz": sample_rate,
            "channels": channels,
            "duration_seconds": duration,
            "split": split,
            "specialist_versions": {
                "rhythm_percussion": RHYTHM_VERSION,
                "spatial_production": SPATIAL_ADAPTER_VERSION,
            },
        }
        records = [rhythm_evidence, spatial_evidence]
        bass_report = None
        tonal_report = None
        if bass_bridge_path is not None:
            completed = subprocess.run(
                [str(bass_bridge_path), str(wav_path)],
                check=True, capture_output=True, text=True,
            )
            bass_report = json.loads(completed.stdout)
            bass_evidence = bass_record(
                bass_report,
                analysis_id,
                {
                    "observations": bass_report["observations"],
                    "coverage": bass_report["coverage"],
                },
            )
            records.append(bass_evidence)
            manifest["specialist_versions"]["bass_character"] = BASS_ADAPTER_VERSION

        if tonal_bridge_path is not None:
            completed = subprocess.run(
                [str(tonal_bridge_path), str(wav_path)],
                check=True, capture_output=True, text=True,
            )
            tonal_report = json.loads(completed.stdout)
            tonal_frame = {
                key: tonal_report[key] for key in (
                    "frame_index", "start_seconds", "end_seconds",
                    "sample_rate_hz", "fft_size", "hop_size", "window_id",
                    "psd_normalization", "psd_reference",
                )
            }
            records.append(tonal_record(tonal_report, analysis_id, tonal_frame))
            manifest["specialist_versions"]["tonal_harmonic"] = TONAL_ADAPTER_VERSION

        packet = assemble_scene_exchange(manifest, records)
        return {
            "scene": packet["scene"],
            "participating_specialists": packet["exchange"]["participating_specialists"],
            "missing_specialists": packet["exchange"]["missing_specialists"],
            "fusion_performed": packet["fusion_performed"],
            "evidence_record_count": len(packet["exchange"]["records"]),
            "evidence_records": packet["exchange"]["records"],
            "rhythm_status": rhythm["status"],
            "spatial_feature_schema": spatial["feature_schema_version"],
            "bass_sufficient_data": (
                bass_report["sufficient_data"] if bass_report is not None else None
            ),
            "tonal_frame_index": (
                tonal_report["frame_index"] if tonal_report is not None else None
            ),
            "tonal_psd_reference": (
                tonal_report["psd_reference"] if tonal_report is not None else None
            ),
            "generator_version": GENERATOR_VERSION,
            "audio_artifact_retained": False,
            "construction_truth_used_as_features": False,
        }
