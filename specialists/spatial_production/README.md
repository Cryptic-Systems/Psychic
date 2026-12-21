# Spatial & Production Specialist

**Specialist ID:** spatial_production  
**Lifecycle:** Synthetic benchmark and DSP-baseline research  
**Mission:** Describe the spatial character of recorded audio through six independent observations.

## Scope

This specialist researches six independent dimensions:

1. Stereo width
2. Depth
3. Placement
4. Movement
5. Ambience
6. Source separation

These dimensions must not be collapsed into one spatial-quality score or assumed to be mutually exclusive. The system must preserve uncertainty and not_observable states.

The specialist does not own the shared Psychic platform, other specialists, or Resonate integration. No shared platform behavior is changed by this work.

## Current approach

The initial development path is reviewer-free and uses original synthetic audio generated specifically for this project. Known generation parameters provide **construction ground truth** for controlled experiments. They do not establish human perceptual truth.

See:
- [Synthetic benchmark plan](annotations/synthetic_benchmark_plan.md)
- [Original pilot sampling plan](annotations/pilot_sampling_plan.md) — retained as historical planning material; not the active data-collection plan.
- [Original annotation guide](annotations/pilot_annotation_guide.md) — retained for future human perceptual review; not a current synthetic-label specification.
- [Original reviewer sheet](annotations/pilot_review_sheet.md) — retained for possible later review.
- [Learning-run readiness plan](synthetic/LEARNING_RUN_PLAN.md) — gates for follow-up experiments and model promotion.
- [Experiment log](EXPERIMENT_LOG.md) — first 500-scene synthetic ridge baseline and per-target results.
- [Rights-cleared human audio learning contract](../../docs/RIGHTS_CLEARED_HUMAN_AUDIO_LEARNING_CONTRACT.md) — future recording intake, consent, annotation provenance, leakage-resistant splits, and withdrawal requirements.
- [Human dataset contract validator](human_dataset_contract.py) — validates future derived-only human annotation records; no raw audio is accepted.

## Development sequence

1. **Generator v0.4 implemented:** deterministic harmonic, percussive, and noise source families, independent per-source placement/movement, and construction-truth manifests live in [synthetic/](synthetic/).
2. **Scenario catalogue expanded:** 31 scenarios rendered across three seeds (93 scene records), including paired dimension probes, counterexamples, source-placement/movement cases, mixed procedural source families, spectral-overlap stress cases, frequency-dependent panning, and movement/content confounds.
3. **Initial DSP probes implemented:** M/S width proxy, inter-channel correlation, channel balance, and windowed ILD trajectory. Depth, ambience, and source separation are explicitly marked not observable by this limited measurement set.
4. Added dry per-source stereo reference exports, controlled harmonic-frequency overlap cases, frequency-dependent low/high-band panning, temporal source diagnostics, and a separate coarse recipe-family holdout axis (harmonic/train, percussive/validation, noise/test). This narrow synthetic-family split is not evidence of generalization to real recordings or unseen instrument domains.
5. **Parameter-sweep builder and audio-only feature extractor implemented and CI-tested:** deterministic single-source scenes with three supervised renderer-setting targets (base pan, movement extent, synthetic width transform); movement cycles remain a nuisance variable. The builder defaults to 300/100/100 splits and metadata-only output. Feature vectors exclude config, IDs, seeds, and paths; targets are stored separately. Exact-signature/render-seed audit exists, while shared split ranges and near-duplicate/OOD checks remain future work.
6. **First synthetic learning run completed:** 500 scenes, 300/100/100 split, ephemeral standardized ridge baseline. Test R² was 0.931 for base-pan setting, 0.451 for synthetic width-transform setting, and -0.075 for movement extent. The result is diagnostic only; the current split shares parameter ranges. Next, improve movement features, inspect coverage, add near-duplicate/parameter-region holdout checks, and run a stronger confirmatory experiment. Keep renderer settings out of model inputs.
7. Add rights-cleared real-audio robustness testing only when per-recording rights are verified. Human listening review can follow when the owner is ready; human judgments remain separate from synthetic construction truth.
8. Only after evidence supports it, define a versioned schema, specialist model, and inference adapter for owner review.

## Non-negotiable safeguards

- Raw audio is transient and must never be uploaded to GitHub or Hugging Face.
- Do not use commercial recordings, copyrighted compositions, or extracted stems as synthetic benchmark material.
- Review licences for third-party code, libraries, and bundled assets used by generators.
- A dataset-level licence tag is not proof of rights for each embedded recording.
- Do not infer spatial labels from genre, artist, metadata, or signal features.
- DSP features are measurements or proxies, never perceptual ground truth.
- Keep construction truth, DSP measurements, provisional perceptual hypotheses, and human judgements separate.
- Preserve uncertainty and dimension-specific observability.
- Do not present synthetic benchmark scores as proof of real-world perceptual accuracy.
- Do not modify shared Psychic platform code or integrate with Resonate during this research phase.

## Status discipline

This workspace contains a validated synthetic/DSP research pipeline and one ephemeral experimental ridge baseline, not a validated or deployed specialist. No persistent rendered training corpus, validated perceptual model, real-audio dataset, or inference adapter is claimed to exist. No human reviewers are required for the initial synthetic benchmark; owner listening review is planned as a later validation step.
