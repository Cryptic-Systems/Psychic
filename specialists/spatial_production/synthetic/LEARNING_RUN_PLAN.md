# First experimental learning run: readiness and protocol

## Purpose

The first run is an engineering experiment: determine whether a small, interpretable model can recover selected **synthetic construction attributes** from generated audio measurements. It is not a model of human perception, a real-music benchmark, or a deployable Psychic specialist.

## Current readiness

The controlled catalogue contains 31 scenarios × 3 seeds = 93 scene records. A deterministic parameter-sweep builder now exists and defaults to 300 train, 100 validation, and 100 test **single-source** scenes. It writes metadata only by default and can render WAVs locally on request. Its initial split audit checks exact configuration-signature and render-seed uniqueness. It checks exact configuration-signature and render-seed uniqueness. An opt-in movement-extent region holdout is now implemented: train [0.0, 0.12], validation [0.12, 0.17], test [0.17, 0.22]. This policy has unit coverage but has not yet been used for a learning run. It is a one-factor extrapolation test, not broad OOD validation.

The parameter-sweep generator, audio-only feature extractor v0.2, and transparent ridge baseline are implemented with CI tests. **Run 001** established the initial baseline; **Run 003** added equal-power pan-inversion trajectory features and improved movement-extent recovery (test R² 0.382 versus -0.075 in Run 001), while pan and width remained broadly similar. Aggregate results are recorded in [EXPERIMENT_LOG.md](../EXPERIMENT_LOG.md). The experiments used 500 ephemeral single-source scenes (300/100/100) with shared parameter ranges; they are exploratory in-distribution synthetic results, not OOD or perceptual validation. No WAVs, feature corpus, or model weights were retained.

## Gates before training

1. **Dataset generation:** parameter-sweep builder implemented and exercised in Run 001. Before a confirmatory run, inspect target/feature distributions and boundary coverage, expand the sweep if needed, and retain only metadata/audits in version control. The optional movement-region holdout is available via `--movement-region-holdout`; it still needs an actual training/evaluation run.
2. **Leakage-resistant splits:** current audit catches exact configuration duplicates and duplicate render seeds. This was sufficient only for a diagnostic baseline. The opt-in movement-region holdout now provides one stronger single-target partition policy. Before a confirmatory run, add near-duplicate/paired-scene grouping and reserve a genuinely independent generator-seed or broader parameter-region evaluation. Keep all windows from one render in one partition. Shared parameter ranges mean Run 001 held-out partitions are not OOD tests.
3. **Target contract:** initial targets are base-pan setting, movement-extent setting, and synthetic-width-transform setting. Movement cycles vary as a nuisance setting, not a target, until temporal-frequency features demonstrate reliable recovery. Each supervised target is explicitly a renderer setting with units; none is a perceptual placement, movement, or width label. Do not add depth, ambience, or source-separation targets without independent evidence.
4. **Feature contract:** audio-only feature extractor v0.2 is implemented with a fixed scalar schema and 50 ms ILD windows. It emits M/S width, inter-channel correlation, channel balance, and summary ILD trajectory statistics. It excludes config, scene IDs, seeds, and paths from model inputs. The v0.2 pan-position variability and p90–p10 excursion features improved movement-setting recovery in Run 003; validate them against width, content, dynamics, and recipe confounds before further promotion.
5. **Abstention contract:** depth, ambience, and perceptual source separation must remain unavailable when the input evidence cannot support them. A model must be able to emit `not_observable` or uncertainty rather than fabricate a score.
6. **Baselines:** Runs 001 and 003 established a constant predictor and standardized ridge baseline. Ridge now improves all three renderer-setting targets over the constant predictor on the shared-range split, but movement needs a held-out-region test and factor-stratified diagnostics. Add a transparent movement-specific DSP heuristic and feature ablations before choosing another model family. Keep each target independent.
7. **Evaluation:** report per-target error, calibration/coverage where applicable, abstention rate, subgroup performance by recipe family and confound, and confidence intervals across independent seeds. Include counterexample analysis. No single aggregate spatial score.
8. **Reproducibility and safety:** pin dependencies, record exact commands and seeds, keep generated WAVs/stems local and transient, and commit only code, schemas, split audits, and aggregate metrics. Never upload raw audio or stems.

## First run scope

Run 001 has completed a narrow supervised baseline for three directly measurable synthetic renderer settings: base pan, movement excursion, and the synthetic stereo-width transform. Pan and width show signal; movement does not. Keep movement cycles as a nuisance variable until an independently tested temporal-frequency feature exists. Treat these as renderer-setting recovery tasks, not perceptual placement, movement, or width judgments. The initial parameter-sweep builder uses one source per scene to reduce source-interaction confounds.

Use only audio-derived measurements as predictive inputs. Generator configurations and manifests may supply targets and audit metadata, but must never enter the feature matrix. Compare learned predictions against transparent signal baselines to establish whether a learned model adds value.

Keep depth, ambience, and perceptual source separation as explicit abstention targets in this first run. They may be added only after suitable independent measurements and validation exist.

## Go/no-go decision

Do not promote Run 001 as a validated model. Before the next confirmatory learning run or any model promotion:
- a rendered local corpus has been generated from a clean checkout and its manifest/audit revalidated;
- feature extraction is deterministic, versioned, and excludes configuration/identity leakage;
- near-duplicate policy is documented, and the movement-region partition policy is tested and evaluated;
- target distributions and rendered-signal coverage are inspected;
- baseline and evaluation scripts reproduce results from a clean checkout;
- depth, ambience, and source-separation abstention is enforced.

Every run should be small, logged, and easy to discard. Synthetic setting recovery is a prerequisite for later perceptual validation, not a substitute for it. No result authorizes real-world accuracy claims or Psychic integration.

## Outputs to retain

- Versioned dataset and feature schemas (metadata only)
- Generator and extractor versions
- Split manifest and leakage audit
- Training configuration and deterministic seeds
- Per-target evaluation, coverage, and abstention reports
- Model weights only if they are reproducible and useful; never include generated audio/stems


## Run 008: nuisance-stratified diagnostic phase

Run 007 confirmed that shared-range synthetic recovery is not the same as extrapolation: movement test R² remained 0.382 on the shared-range split but -31.481 on the disjoint movement-region test. Per-feature movement correlations were weak (about 0.19–0.24 in the test partition). Do not promote the movement regressor.

The next phase retains four nuisance strata alongside each extracted row solely for evaluation: procedural source recipe, synthetic width band, movement-cycle band, and source-level band. The model still receives only the fixed audio-derived feature vector. Per-target subgroup reports compare ridge against the train-mean constant baseline and expose subgroup sample counts. These reports are descriptive; small groups must not be overinterpreted, and they do not replace confidence intervals or independent seed/family holdouts.

Run 008 should answer whether the weak movement signal is consistent across source recipes and width/rate/level conditions. If performance collapses in specific strata, investigate the feature confound before changing model families. The next model comparison should include a transparent movement heuristic built from temporal pan trajectory statistics, with thresholds calibrated only on training data and assessed on untouched validation/test data. Any thresholded output must include an uncertainty/abstention region. No DSP threshold becomes a perceptual movement label.

The branch is isolated as `research/spatial-production-stage-b`; no merge to `main`, production adapter, Resonate integration, or shared-platform changes are authorized by this experiment.


## Run 009 gate — transparent movement diagnostic

Run 008 found that the shared-range movement regressor's apparent success is uneven: it performs well on harmonic/noise textures but fails on percussive textures, degrades with wide synthetic width and loud levels, and does not extrapolate to a disjoint movement-extent region. Run 009 must not train another unconstrained regressor and call it movement detection.

1. Implement an interpretable signal-level diagnostic with separate outputs for pan-trajectory excursion and content stability. A high excursion with unstable content is ambiguous, not a movement-positive label.
2. Test controlled counterexamples: fixed-pan percussive content changes, fixed-pan level changes, stable-content moving pan, changing width, and low-energy/silent windows.
3. Keep all nuisance strata out of predictive inputs. Fit/calibrate thresholds using train only, select operating points on validation, then evaluate once on held-out test and movement-region holdout.
4. Emit confidence/evidence fields and an explicit abstention state for insufficient or conflicting evidence. Do not promote DSP thresholds to perceptual labels.
5. Preserve the distinction between renderer construction truth, signal-level measurements, provisional hypotheses, and human judgments. Perceptual movement and causal attribution remain not observable without suitable human evidence.
