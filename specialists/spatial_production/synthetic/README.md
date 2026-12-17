# Synthetic generator (v0.1)

A standard-library-only procedural stereo-scene generator. It creates original harmonic/noise textures, applies explicit spatial controls, writes a stereo PCM16 WAV, and writes a JSON sidecar containing the exact construction parameters.

## Run

From this directory:

```bash
python generator.py --output /tmp/psychic_scene.wav --seed 11 --sources 3 --pan -0.25 --movement 0.4 --width 0.7 --reverb-decay 0.9
python -m unittest -v
```

The WAV and `.wav.json` sidecar are runtime artifacts. Keep them outside the repository; do not commit or upload audio.

## Controls

- `placement_pan`: static pan position, -1 (left) to +1 (right).
- `movement_extent`: sinusoidal pan excursion around the static position.
- `stereo_width`: amount of delayed polarity-opposed side component.
- `reverb_decay_s`: decay parameter for a deterministic feedback-delay ambience field; zero is dry.
- `direct_to_reverb_db`: direct-to-generated-wet balance when reverb is enabled.
- `source_count` and `source_spacing_hz`: known mixture construction and spectral spacing.

The parameters are construction truth, not perceptual labels. This initial renderer is a controlled test-signal instrument, not a realistic room or production simulator. In particular, source count does not prove perceptual separability, and the width control is not a universal measure of perceived width.

## Design constraints

- Pure Python standard library; no runtime dependency added to Psychic.
- Deterministic seed handling and versioned manifest.
- Audio is written only to the caller-selected runtime path.
- No audio assets, commercial recordings, or third-party samples are bundled.
