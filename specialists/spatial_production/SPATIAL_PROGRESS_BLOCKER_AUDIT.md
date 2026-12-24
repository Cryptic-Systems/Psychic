# Spatial Specialist Progress Blocker Audit

**Date:** 2026-12-23  
**Branch:** `research/psychoacoustic-foundation`  
**Audited commit before this report:** `41d9a938069ef8b31fa39bf621c055672f865562`  
**Scope:** repository architecture, synthetic data/targets, feature extraction, training/evaluation, recent CI artifacts, and the outstanding listening-pilot work.

## Executive finding

Spatial has made real engineering progress: deterministic rendering, audio-only feature extraction, reproducible tests, controlled counterfactuals, and several useful failure analyses now exist. But it has **not yet become a validated spatial-perception specialist**. The project is still primarily a synthetic renderer-setting research pipeline.

The main blocker is not insufficient model complexity. It is a mismatch between what the specialist is expected to understand (six perceptual/production dimensions in real, usually multi-source recordings) and what the current pipeline can supervise and measure (three synthetic renderer controls, mostly from single-source procedural scenes).

Consequently, some random-split metrics improve while the evidence needed to demonstrate real progress remains absent. More model tuning against the same generator is unlikely to resolve this.

## Findings ranked by impact

### P0 — No perceptual target or real-recording evaluation

**Evidence**
- `specialists/spatial_production/README.md` explicitly describes the lifecycle as synthetic benchmark and DSP-baseline research, and says no validated perceptual model, real-audio dataset, or inference adapter exists.
- `synthetic/tiered_training.py` states that its “Gold” labels are exact renderer construction truth, not human review. Its output sets `human_gold_present: false`.
- The current supervised targets are only `base_pan_setting`, `movement_extent_setting`, and `stereo_width_transform_setting`.
- Depth, ambience, and perceptual source separation are not evaluated by this baseline.
- Issue #64, “Prepare the first listening pilot,” remains open. It calls for blind multi-dimensional annotation and reviewer-agreement review; the pilot has not been completed.

**Why it blocks progress**

The specialist's mission is to describe width, depth, placement, movement, ambience, and source separation in recordings. The training objective instead recovers known settings of the project's own renderer. Those are different tasks. A model can become better at decoding the renderer without becoming better at describing real music.

There is currently no human-grounded metric against which improvement in the intended task can be measured. Green CI proves reproducibility and test correctness, not perceptual accuracy.

**Priority:** Critical. Establish a small, rights-cleared, blinded, double-annotated listening pilot before claiming progress on perceptual dimensions.

### P0 — Single-source training does not match the mixture problem

**Evidence**
- The main parameter sweep in `synthetic/parameter_sweep.py` generates `source_count=1` scenes.
- The primary movement features are derived from a single aggregate stereo ILD trajectory. `feature_extraction.py` explicitly describes equal-power pan inversion as assuming a single mono source without width/content confounds.
- In a real mix, the left/right RMS trajectory is an energy-weighted aggregate of all active sources. It is not the trajectory of any one source.
- Separate mixture ambiguity experiments have already shown substantial false alarms and misses in difficult multi-source conditions; the current feature vector does not identify which source, if any, is moving.

**Why it blocks progress**

A single global movement-extent target is not well-defined for a mixture containing several stationary and moving sources. The model is being asked to infer a source-level property from a mixture-level measurement without a source attribution mechanism.

**Priority:** Critical. Define mixture-level outputs (e.g. movement present/absent/ambiguous) separately from source-level movement. Do not regress a single source's movement extent from an unseparated mixture unless source attribution is available.

### P1 — Movement performance is split-dependent and does not transfer

**Evidence from Spatial Synthetic run 222 (commit `8f0965f...`)**
- Shared-range mixed-condition test: movement-extent R² **0.734**, MAE **0.0271**.
- Disjoint movement-region test (train 0–0.12, validation 0.12–0.17, test 0.17–0.22): R² **-23.36**, MAE **0.0691**.
- Controlled movement-isolation test with nuisance factors fixed: ridge R² **0.213**, MAE **0.0134**.
- A one-feature affine calibration selected on validation in the isolated condition reached test R² approximately **1.0**, but the frozen calibration transferred to the mixed-condition holdout at R² **-14.62**, MAE **0.0474**.
- Independently calibrated mixed-condition movement remained poor (test R² **-14.60**, MAE **0.0452**).

**Interpretation**

The high shared-range result is not evidence of robust movement understanding. The isolated one-feature result demonstrates that the signal can be recovered in a deliberately controlled renderer condition; the collapse after nuisance factors are restored demonstrates that this mapping is not stable. The disjoint-region R² is sensitive to the narrow target variance, so MAE should be read alongside it; both metrics still show a large transfer gap.

**Priority:** High. Stop treating random-split movement scores as a promotion metric. Require cross-condition, cross-source-family, multi-source, and ultimately real-recording validation.

### P1 — Movement features are confounded by mixture geometry

**Evidence**
- The earlier matched factorial movement/geometry/width audit found static geometry can strongly change pan trajectory summaries even when all sources are stationary. In one reported condition, static geometry changed pan total variation by about **1.06**, while the one-moving-source contrast changed it by about **0.055**.
- The feature-group audit shows that ILD and pan descriptors respond to several interventions, not just movement.
- `dsp_measurements.py` computes windowed RMS ILD. It does not estimate source-specific trajectories, and the feature extractor does not include a primary ITD or frequency-resolved ILD representation.

**Important qualification to the latest feature-group report**

The latest feature-group audit uses different scene recipes for different interventions: the movement intervention is one harmonic source, while static geometry and stereo-width interventions use two sources (harmonic plus noise). Each before/after pair is matched internally, but cross-intervention effect magnitudes are **not a fully matched selectivity comparison**. The values 0.920 (movement) and 0.958 (static geometry) for pan total variation are a useful warning, not a controlled estimate that geometry is more influential than movement. A new factorial must apply movement and nuisance changes to the same source recipe, source count, seeds, and underlying source waveforms.

**Priority:** High. Rebuild the identifiability experiment as a common-base factorial, with the same source material and matched trajectories across static/moving, placement, width, content, level, and source-count conditions.

### P1 — The M/S width feature has a scale-dependent floor bug

**Evidence**
- `synthetic/dsp_measurements.py` computes the M/S ratio as:
  `10 * log10(max(side_energy, 1e-20) / max(mid_energy, 1e-20))`.
- For exact or near-mono material, side energy can be zero or below the fixed absolute floor. The denominator still changes with signal gain, so the reported ratio changes when only the overall level changes.
- In the latest feature-group artifact, a level-only intervention changed `mid_side_energy_ratio_db` by about **15.0 dB**, while almost every other feature remained effectively unchanged.

**Why it blocks progress**

The M/S ratio should be invariant to common gain when the signal is otherwise unchanged. The fixed absolute numerator floor violates that property near mono and creates a false level dependency. This contaminates a core width feature and any model using it.

**Priority:** High. Use a ratio-relative floor (or mark the exact-mono ratio as a censored/undefined lower bound) and add a regression test comparing the same near-mono signal at multiple gains. Re-evaluate affected width and movement audits after the measurement correction.

### P1 — The current content descriptors are too sparse to control important confounds

**Evidence**
- `content_characterization.py` uses 256-sample frames at the current 12 kHz synthetic sample rate and only 12 Goertzel bins, with the highest bin index 64.
- The highest measured frequency is therefore 64 × 12000 / 256 = **3000 Hz**. The feature is not a full-band spectral centroid, despite the broad-sounding name.
- The six content descriptors are global summaries; they do not describe frequency-dependent motion or source-specific content changes.

**Why it blocks progress**

Content and timbral changes can masquerade as spatial movement in RMS ILD. A sparse low/mid-frequency descriptor set cannot reliably characterize all of the content changes that need to be ruled out, particularly in bright/percussive material.

**Priority:** Medium-high. Replace or supplement the sparse probes with a validated multiband representation, document its effective frequency coverage, and test content-change counterexamples at matched spatial settings.

### P2 — Silver targets are derived from the same features being trained on

**Evidence**
- `tiered_training.py::silver_proxy_targets` derives movement extent from `pan_position_p90_p10_range`, base pan from mean ILD, and width from the M/S ratio.
- These same measurements are also inputs to the ridge model.
- Silver labels are downweighted, but there is no reported gold-only versus gold-plus-silver ablation demonstrating that the proxy labels improve held-out construction-truth performance.

**Why it matters**

This is self-training from the model's own input measurements, not independent supervision. It may regularize toward a chosen heuristic, but it cannot provide new evidence that the heuristic is correct. It can also obscure whether performance comes from construction truth or the proxy loop.

**Priority:** Medium. Run a paired gold-only / gold-plus-silver ablation on identical splits. Keep the word “Gold” explicitly qualified as synthetic construction truth until human-reviewed labels exist.

### P2 — Validation is not yet broad enough for the six-dimension mission

**Evidence**
- Main training is single-source and within one procedural renderer.
- Movement region holdout tests one target range, not independent source families or a different renderer.
- Existing source-kind strata are limited by the single-source sweep.
- There is no real-recording holdout, blinded human agreement benchmark, or cross-renderer benchmark.

**Priority:** Medium-high. Build a small but genuinely independent evaluation set. For synthetic data, hold out source recipes and renderer transformations, not only seeds and target ranges. For perceptual claims, use the listening pilot.

### P2 — Research activity is not organized around a single promotion scoreboard

**Evidence**
- There are many separate synthetic, mixture, identifiability, and abstention workflows. The latest run correctly reports several challengers as rejected, but passing those workflows does not imply model progress.
- The experiment log records useful failures, but there is no single versioned promotion table tying each of the six specialist dimensions to a target definition, dataset, baseline, independent test, and acceptance criterion.

**Why it matters**

The team can spend substantial effort creating more diagnostics without closing the evidence gap. We need fewer experiments with a clear decision each can unlock.

**Priority:** Medium. Maintain one dimension-by-dimension scoreboard and require every experiment to state which promotion gate it can pass or fail.

## Recommended recovery plan

### Gate 1 — Correct measurement integrity
1. Fix the M/S ratio floor and add gain-invariance tests.
2. Add explicit feature validity/censoring for near-mono, low-energy, and insufficiently supported measurements.
3. Verify the 12 kHz / 3 kHz content-feature coverage and introduce multiband content measurements.
4. Re-run the feature-scale and movement/geometry/width audits after the feature correction.

### Gate 2 — Rebuild the movement identifiability benchmark
1. Use common-base matched scenes: identical source count, source waveforms, content, levels, and seeds.
2. Cross static/moving trajectories with source placement, stereo width, channel gain balance, content modulation, source count, and relative source levels.
3. Include one, two, and multiple simultaneous sources; define mixture-level movement separately from source-specific movement.
4. Include smooth, reversing, periodic, abrupt, and stationary controls.
5. Report per-feature paired deltas and uncertainty across independent seeds; avoid comparing heterogeneous feature units or unmatched intervention recipes.
6. Compare the learned model against simple transparent baselines and report gold-only versus silver-assisted results.

### Gate 3 — Establish perceptual validity
1. Complete the small listening pilot described in issue #64 using rights-cleared excerpts.
2. Blind reviewers to metadata and model output; double-annotate a subset.
3. Preserve separate observations for width, depth, placement, movement, ambience, and separation, including “unclear/not observable.”
4. Measure reviewer agreement and adjudicate ambiguous dimensions before freezing label definitions.
5. Keep artist/recording groups isolated across splits.

### Gate 4 — Promote only demonstrated dimensions
A dimension is promotable only when it has:
- a clearly defined task and unit;
- a valid measurement/feature contract;
- a documented baseline;
- independent test coverage across source families and mixtures;
- calibrated uncertainty/abstention;
- human agreement evidence for perceptual claims;
- repeatable improvement over the baseline on untouched data.

Until then, retain the dimension as measured proxy, research-only, or not observable.

## Bottom line

Spatial has improved as an engineering research pipeline, but the evidence does not show that it has improved as a real-recording spatial-perception specialist. The strongest blockers are the missing perceptual evaluation set, the single-source-to-mixture mismatch, unstable movement measurements under nuisance conditions, and at least one concrete M/S scale-invariance bug.

The recommended next work is **measurement correction plus a genuinely matched movement/mixture benchmark**, not another unconstrained model or another abstention heuristic. No production integration, shared-platform change, or merge is implied by this audit.


## Re-audit addendum — 2026-12-24

**Current branch head at re-audit:** `3168c4dc2b9e59a19b483f5f0e2c995ca87c9cab`

### Measurement-integrity correction: M/S scale floor

The earlier P1 finding about the fixed absolute M/S numerator floor is **resolved in the current research branch**. `synthetic/dsp_measurements.py` now uses a side-to-mid ratio floor relative to mid energy, reports near-zero mid energy as an explicitly upper-censored state, and abstains on insufficient total signal energy. The test suite includes common-gain invariance for mono and near-mono signals and explicit silence abstention. The current branch-head CI run (51533575698) passed Linux, Windows, Android NDK, Flutter FFI and dataset-contract validation. This closes the identified numerical scale-floor defect; it does not establish that M/S ratio is a perceptually valid width measure.

### Listening-pilot protocol consistency

The pilot documents previously disagreed on sample size, excerpt duration, reviewer coverage and ordinal scale. The protocol is now aligned to:
- 30 rights-cleared excerpts, 20–30 seconds each;
- three independent reviewers per excerpt (90 primary annotations);
- six blind repeat excerpts per reviewer after at least seven days;
- six independent dimensions, each scored 0–3 using the reviewer-guide anchors, with separate `uncertain` and `not observable` states.

No excerpts have been acquired or rights-cleared, no reviewers have been recruited, and no labels exist. This documentation correction does not close the P0 perceptual-validation blocker.

### Remaining promotion blockers

The principal unresolved blockers remain the absence of rights-cleared recordings and human annotations, mixture/source attribution ambiguity, and lack of independent real-recording evaluation. The matched false-movement confound audit has now been replicated across independent seeds and documents that stationary frequency-dependent panning and combined confounds can create temporal-ILD changes resembling movement. Therefore no movement classifier or perceptual model should be promoted from the synthetic results. The next useful gate is completion of the rights-cleared listening pilot, not another regression model fitted to the same renderer.
