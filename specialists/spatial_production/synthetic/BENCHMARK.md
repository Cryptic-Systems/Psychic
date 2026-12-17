# Synthetic benchmark catalogue

This directory contains the deterministic renderer, per-source reference exporter, and versioned scenario catalogue.

## Run

From this directory:

```bash
python -m unittest -v
python benchmark.py --manifest-only --output-dir /tmp/psychic-spatial-manifest
python benchmark.py --output-dir /tmp/psychic-spatial
```

The current catalogue contains 31 scenarios rendered across seeds 101, 202, and 303 (93 scene records). It includes paired width, placement, movement, ambience, depth-proxy, and source-count cases; counterexamples; independent source-position/motion; mixed source recipes; spectral-overlap stress cases; three dedicated recipe-family split cases; frequency-dependent low/high-band pan controls; and paired movement-confound cases (fixed pan with changing source recipes versus moving pan with stable harmonic recipes).

The default render writes WAVs, JSON sidecars, and selected dry per-source stereo references under the caller's output directory (default `/tmp`). No generated audio or references belong in Git or Hugging Face.

## Two distinct split axes

- **Seed split:** seed 101=train, 202=validation, 303=test. All scenarios rendered with one seed stay on that seed split.
- **Coarse recipe-family split:** the dedicated homogeneous harmonic case is train, homogeneous percussive is validation, and homogeneous noise is test. These are marked in `recipe_split`; other scenarios are explicitly `not_in_recipe_holdout`.

The recipe-family split is deliberately narrow. It tests transfer across three broad procedural source families, not unseen instruments, real recordings, arbitrary sound-design recipes, or broad acoustic domains. Mixed-family cases are excluded from this recipe split. Do not pool the two split axes as if they were one independent evaluation. The present catalogue is a test fixture, not a sufficient training corpus.

## Source-reference semantics

For source-count, source-recipe, spectral-overlap, recipe-family, frequency-dependent-pan, and movement-confound scenarios, the renderer exports one stereo reference per source. Each reference preserves that source's pan and movement but is **pre-width and pre-reverb**. A shared gain is applied across all references, so their sum reconstructs the dry spatialized mixture within PCM quantization. They do not sum to the final effected mixture.

Reference availability gives construction truth for source identity and contribution; it does not establish that a human listener would perceive the sources as separate.

## Spectral overlap

`source_frequency_offsets_hz` can place harmonic sources at separated, nearby, or identical fundamental frequencies. These are controlled harmonic-overlap probes, not a full psychoacoustic masking model. Source family, harmonic structure, temporal envelopes, level, and spatial cues still affect any masking interpretation.

## Movement versus content-change confounds

`movement_content_change_fixed_pan` holds each source pan stationary while using percussive/noise recipes; `movement_constant_content_pan` keeps harmonic recipes while one source moves. The temporal diagnostic reports per-source windowed ILD trajectories separately from adjacent-window spectral similarity and RMS. These are separate change indicators, not a causal movement detector: content can still influence broadband ILD, and an ILD trajectory is not proof of intentional movement. The benchmark provides controlled counterexamples for estimator testing, not perceptual labels.

## Interpretation and limits

The depth-proxy pair varies direct-to-generated-reverb balance while holding decay fixed. It is a controlled signal transformation, not a physical-distance label. Source-count and reference tests measure known mixture construction, not perceptual separation quality.

The current DSP probe reports M/S side-to-mid energy, inter-channel correlation, channel balance, and windowed ILD. It explicitly abstains from depth, ambience, and source-separation conclusions. None of these measurements are human perceptual labels.

## Next

Expand the controlled parameter space, evaluate DSP proxies across independent seeds and parameter combinations, quantify failure and abstention, then follow the readiness gates in [LEARNING_RUN_PLAN.md](LEARNING_RUN_PLAN.md) before fitting any model.
