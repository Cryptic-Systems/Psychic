# Synthetic generator, source references, and DSP probes (v0.5)

A standard-library-only procedural stereo-scene generator. It creates original harmonic, percussive, and noise textures, supports per-source placement/movement and explicit frequency offsets, writes stereo PCM16 WAV, and records exact construction parameters in a JSON sidecar. Companion exporters provide dry per-source stereo references for selected benchmark cases.

## Run

From this directory:

```bash
python generator.py --output /tmp/psychic_scene.wav --seed 11 --sources 3 --pan -0.25 --movement 0.4 --width 0.7 --reverb-decay 0.9
python benchmark.py --manifest-only --output-dir /tmp/psychic-spatial-manifest
python benchmark.py --output-dir /tmp/psychic-spatial
python -m unittest -v
```

WAVs and JSON sidecars/references are runtime artifacts. Keep them outside the repository; do not commit or upload audio.

## Controls

- `placement_pan`: shared base pan, -1 (left) to +1 (right).
- `source_pan_offsets`: optional independent per-source offsets; length must equal source count.
- `movement_extent`: shared sinusoidal pan excursion.
- `source_movement_extents`: optional independent per-source movement amounts.
- `source_kinds`: optional per-source `harmonic`, `percussive`, or `noise` recipe.
- `source_frequency_offsets_hz`: optional per-source offsets from the seeded base frequency.
- `stereo_width`: amount of delayed polarity-opposed side component.
- `reverb_decay_s`: deterministic feedback-delay ambience field; zero is dry.
- `direct_to_reverb_db`: direct-to-generated-wet balance when reverb is enabled.
- `source_count` and `source_spacing_hz`: known mixture construction and spectral spacing.

These parameters are construction truth, not perceptual labels. The generator is a controlled test-signal instrument, not a realistic room or production simulator. Source count does not prove perceptual separability; recipe families are synthetic abstractions, not instrument recordings.

## Source references

`source_references.py` exports one stereo reference per source for selected benchmark cases. References preserve configured source pan/movement and use a shared gain, but are pre-width and pre-reverb; they sum to the dry spatialized mixture within PCM quantization, not the final effected mix. Keep references outside the repository.

## Frequency-dependent panning

The generator supports a controlled one-pole two-band pan transform per source. Separate low-band and high-band pan offsets are applied around a configurable crossover (700 Hz by default). This allows counterfactual scenes where similar source spectra occupy opposite low/high spatial positions, compared with co-located controls. It is a deliberately simple synthetic effect, not a claim about production practice or human localization.

## Pairwise and temporal diagnostics

- `source_diagnostics.py` compares source pairs using coarse log-frequency Goertzel-profile cosine similarity and distance between mean windowed inter-channel level differences (ILD).
- `temporal_diagnostics.py` computes aligned 250 ms windows at a 125 ms hop by default, reporting per-window spectral-profile similarity and broadband ILD distance, with valid-window counts and summary statistics. Window and hop are configurable.

These are construction-level engineering proxies. They are not psychoacoustic masking estimates, source-separation scores, or human perceptual judgments. Silent/insufficient windows abstain. Temporal similarity does not establish simultaneous masking or audibility; changing source content can alter both spectral and spatial signatures independently of panning.

The temporal probe also reports per-source windowed ILD trajectories, adjacent-window spectral similarity, and RMS as separate spatial/content-change indicators. Paired benchmark cases hold pan fixed while source recipes vary, and vary pan while harmonic recipes remain stable. This supports confound testing but does not identify causality or justify a perceptual movement label.\n\n## DSP measurements

`dsp_measurements.py` reports M/S side-to-mid energy ratio (width proxy), inter-channel correlation and channel balance, and windowed ILD trajectory (placement/movement proxy). It explicitly marks depth, ambience, and source separation as not observable from this limited measurement set.

## Design constraints

- Pure Python standard library; no runtime dependency added to Psychic.
- Deterministic seed handling and versioned manifests.
- Audio is written only to caller-selected runtime paths.
- No audio assets, commercial recordings, or third-party samples are bundled.
- Seed holdout and coarse procedural-family holdout are separate axes. The dedicated recipe split uses harmonic/train, percussive/validation, and noise/test cases; mixed-family cases are excluded. This narrow synthetic-family test is not evidence of real-world generalization.
