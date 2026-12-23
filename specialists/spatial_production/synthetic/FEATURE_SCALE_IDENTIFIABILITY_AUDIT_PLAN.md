# Spatial feature-scale and identifiability audit plan

**Status:** preregistered research design; not a model change  
**Branch:** `research/psychoacoustic-foundation`

## Question

Do the current audio-only Spatial features respond reproducibly to controlled changes in (a) movement, (b) source geometry/separation cues, and (c) stereo-width construction, and are those responses large relative to the feature's ordinary between-seed variation?

This audit measures engineering-feature sensitivity. It does not establish perceptual importance, source-separation accuracy, or real-recording generalization.

## Why raw changed-feature counts are insufficient

A nonzero delta may be arbitrarily small, and features have incompatible units (dB, Hz, correlation, bounded pan proxies, and counts). Do not pool raw deltas or rank features by raw magnitude. Do not introduce a universal epsilon or hand-picked perceptual threshold.

## Feature-specific scale protocol

For each feature independently and each matched experiment family:

1. Render at least 30 independent base seeds with a fixed declared source recipe.
2. For each base seed, retain the baseline feature vector and its paired one-factor treatment feature vector. Keep the seed as the unit of pairing.
3. Estimate the baseline feature scale as the normal-consistent MAD of baseline values: `1.4826 * median(abs(x - median(x)))`. This is a descriptive robust spread, not a perceptual just-noticeable difference.
4. Report the paired median absolute delta in the feature's native unit, its paired-seed distribution (p10, p50, p90), and the ratio `median(abs(paired_delta)) / baseline_MAD` only when baseline MAD is strictly positive.
5. When baseline MAD is zero, report the normalized ratio as unavailable; retain the native-unit delta. Do not add an arbitrary floor.
6. Report status/validity coverage separately. Never replace abstentions with zero deltas.
7. Do not compare normalized ratios across features as perceptual salience. They describe perturbation size relative to the observed baseline spread in this experiment only.

All scale estimates must use baseline scenes only. No model fitting or threshold selection is part of this audit.

## Matched experiment families

### A. Movement identifiability

Hold source recipe, source count, static source pans, stereo transform, envelope recipe, and all nuisance settings fixed. Compare static movement extent against several nonzero movement extents, with independent seeds. Include reciprocal source trajectories where supported. Report broadband trajectory features and the frame-local/frequency-resolved movement measurements separately. A static-content control must ensure that content changes alone do not masquerade as movement.

### B. Geometry and separation-cue identifiability

Use the same source waveforms and source count in every paired render. Vary one parameter at a time:
- inter-source pan separation, with source levels and spectral spacing fixed;
- spectral spacing/overlap, with source pans fixed;
- source level imbalance, with both geometry and spectral spacing fixed.

Use rendered per-source references only for construction-side diagnostics, never as extractor inputs. A stereo-width transform is not a substitute for source separation; report geometry and width families separately.

### C. Stereo-width identifiability

Use matched mono/narrow/wide render transformations on the same underlying source mixture, preserving source timing, relative levels, and movement. Measure M/S ratio, inter-channel correlation, and pan-trajectory features. Explicitly audit whether the width transform changes movement features despite unchanged source trajectories.

## Reporting and decision gates

- Publish per-feature native-unit paired deltas, baseline MAD, normalized effect ratio (when defined), status transitions, and valid-pair count.
- Stratify by source recipe only as a diagnostic; do not pool across recipes when directions conflict.
- Keep all test seeds untouched until the analysis code and reporting schema are frozen.
- If an effect is not repeatable across seeds or changes direction across source recipes, record it as ambiguous rather than adding model complexity.
- No production feature, estimator, confidence score, or abstention threshold is promoted from this audit.
- Keep audio, stems, and per-scene rendered material ephemeral; retain aggregate metadata only.

## Exit criteria

The audit is complete only when all three experiment families have paired controls, independent seed replication, explicit feature scales, validity reporting, and passing regression tests. Results must be documented as synthetic construction evidence, not perceptual truth.
