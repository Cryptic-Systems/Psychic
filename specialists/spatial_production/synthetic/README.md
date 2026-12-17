# Synthetic generator and DSP probes (v0.2)

A standard-library-only procedural stereo-scene generator. It creates original harmonic, percussive, and noise textures, applies independent per-source static placement and movement controls, writes stereo PCM16 WAV, and records exact construction parameters in a JSON sidecar.

## Run

From this directory:

```bash
python generator.py --output /tmp/psychic_scene.wav --seed 11 --sources 3 --pan -0.25 --movement 0.4 --width 0.7 --reverb-decay 0.9
python benchmark.py --manifest-only --output-dir /tmp/psychic-spatial-manifest
python -m unittest -v
```

The WAV and `.wav.json` sidecar are runtime artifacts. Keep them outside the repository; do not commit or upload audio.

## Controls

- `placement_pan`: shared base pan, -1 (left) to +1 (right).
- `source_pan_offsets`: optional independent per-source offsets; length must equal source count.
- `movement_extent`: shared sinusoidal pan excursion.
- `source_movement_extents`: optional independent per-source movement amounts.
- `source_kinds`: optional per-source `harmonic`, `percussive`, or `noise` recipe.
- `stereo_width`: amount of delayed polarity-opposed side component.
- `reverb_decay_s`: deterministic feedback-delay ambience field; zero is dry.
- `direct_to_reverb_db`: direct-to-generated-wet balance when reverb is enabled.
- `source_count` and `source_spacing_hz`: known mixture construction and spectral spacing.

The parameters are construction truth, not perceptual labels. This remains a controlled test-signal instrument, not a realistic room or production simulator. Source count does not prove perceptual separability; recipe families are synthetic abstractions, not instrument recordings.

## DSP measurements

`dsp_measurements.py` reports:
- M/S side-to-mid energy ratio (width proxy).
- Inter-channel correlation and channel balance.
- Windowed inter-channel level-difference trajectory (placement/movement proxy).

It explicitly marks depth, ambience, and source separation as not observable from this limited measurement set. No perceptual scores are emitted. These measurements are content-dependent and must not be interpreted as human listening judgments.

## Design constraints

- Pure Python standard library; no runtime dependency added to Psychic.
- Deterministic seed handling and versioned manifests.
- Audio is written only to caller-selected runtime paths.
- No audio assets, commercial recordings, or third-party samples are bundled.
- Seed holdout is implemented; source-recipe holdout is still pending.
