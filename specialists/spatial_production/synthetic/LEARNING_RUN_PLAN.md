# First experimental learning run: readiness and protocol

## Purpose

The first run is an engineering experiment: determine whether a small, interpretable model can recover selected **synthetic construction attributes** from generated audio measurements. It is not a model of human perception, a real-music benchmark, or a deployable Psychic specialist.

## Current readiness

The controlled catalogue contains 31 scenarios × 3 seeds = 93 scene records. A deterministic parameter-sweep builder now exists and defaults to 300 train, 100 validation, and 100 test **single-source** scenes. It writes metadata only by default and can render WAVs locally on request. Its initial split audit checks exact configuration-signature and render-seed uniqueness. It does not yet provide near-duplicate detection or parameter-region/OOD holdouts; the three partitions share the same parameter ranges.

The parameter-sweep generator, audio-only feature extractor, and transparent ridge baseline are implemented with CI tests. **Run 001 completed** on 500 ephemeral scenes (300/100/100); aggregate results are recorded in [EXPERIMENT_LOG.md](../EXPERIMENT_LOG.md). Base-pan setting recovery was strong (test R² 0.931), width-transform recovery was partial (test R² 0.451), and movement-extent recovery failed (test R² -0.075). No WAVs, feature corpus, or model weights were retained. This is an exploratory in-distribution synthetic result, not a validated specialist or real-audio result.

## Gates before training

1. **Dataset generation:** parameter-sweep builder implemented and exercised in Run 001. Before a confirmatory run, inspect target/feature distributions and boundary coverage, expand the sweep if needed, and retain only metadata/audits in version control.
2. **Leakage-resistant splits:** current audit catches exact configuration duplicates and duplicate render seeds. This was sufficient only for a diagnostic baseline. Before the next confirmatory run, add near-duplicate/paired-scene grouping or a stronger partition policy, and reserve a genuinely independent parameter-region or generator-seed evaluation. Keep all windows from one render in one partition. Shared parameter ranges mean Run 001 held-out partitions are not OOD tests.
3. **Target contract:** initial targets are base-pan setting, movement-extent setting, and synthetic-width-transform setting. Movement cycles vary as a nuisance setting, not a target, until temporal-frequency features demonstrate reliable recovery. Each supervised target is explicitly a renderer setting with units; none is a perceptual placement, movement, or width label. Do not add depth, ambience, or source-separation targets without independent evidence.
4. **Feature contract:** audio-only feature extractor v0.1 is implemented with a fixed scalar schema and 50 ms ILD windows. It emits M/S width, inter-channel correlation, channel balance, and summary ILD trajectory statistics. It excludes config, scene IDs, seeds, and paths from model inputs. Improve temporal features for movement and document nullable-feature handling before further fitting.
5. **Abstention contract:** depth, ambience, and perceptual source separation must remain unavailable when the input evidence cannot support them. A model must be able to emit `not_observable` or uncertainty rather than fabricate a score.
6. **Baselines:** Run 001 established a constant predictor and standardized ridge baseline. Ridge improved pan and width over the constant predictor but failed on movement extent. Add a transparent movement-specific DSP heuristic and feature ablations before choosing another model family. Keep each target independent.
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
- near-duplicate and partition policy is documented and tested;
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
