# First experimental learning run: readiness and protocol

## Purpose

The first run is an engineering experiment: determine whether a small, interpretable model can recover selected **synthetic construction attributes** from generated audio measurements. It is not a model of human perception, a real-music benchmark, or a deployable Psychic specialist.

## Current readiness

The controlled catalogue contains 31 scenarios × 3 seeds = 93 scene records. A deterministic parameter-sweep builder now exists and defaults to 300 train, 100 validation, and 100 test **single-source** scenes. It writes metadata only by default and can render WAVs locally on request. Its initial split audit checks exact configuration-signature and render-seed uniqueness. It does not yet provide near-duplicate detection or parameter-region/OOD holdouts; the three partitions share the same parameter ranges.

The parameter-sweep generator and audio-only feature extractor are implemented with CI tests. The feature vector excludes config, scene ID, seed, and file paths; target metadata is carried separately. However, no rendered training corpus, extracted feature dataset, fitted model, model card, or inference adapter exists yet. The 500-scene default is a starting experiment size, not proof of adequate coverage.

## Gates before training

1. **Dataset generation:** parameter-sweep builder implemented. Next, render a local reproducible corpus, inspect distributions and boundary coverage, and retain only metadata/audits in version control. Expand the sweep if coverage diagnostics show gaps.
2. **Leakage-resistant splits:** current audit catches exact configuration duplicates and duplicate render seeds. Before model fitting, add near-duplicate/paired-scene grouping or a stronger partition policy, and reserve a genuinely independent parameter-region or generator-seed evaluation. Keep all windows from one render in one partition. Shared parameter ranges mean current held-out partitions are not OOD tests.
3. **Target contract:** initial targets are base-pan setting, movement-extent setting, and synthetic-width-transform setting. Movement cycles vary as a nuisance setting, not a target, until temporal-frequency features demonstrate reliable recovery. Each supervised target is explicitly a renderer setting with units; none is a perceptual placement, movement, or width label. Do not add depth, ambience, or source-separation targets without independent evidence.
4. **Feature contract:** initial audio-only feature extractor v0.1 is implemented with a fixed scalar schema and 50 ms ILD windows. It currently emits M/S width, inter-channel correlation, channel balance, and summary ILD trajectory statistics. Document normalization and nullable-feature handling before model fitting. Do not feed manifests, file names, seeds, or generator settings into the model as predictive features.
5. **Abstention contract:** depth, ambience, and perceptual source separation must remain unavailable when the input evidence cannot support them. A model must be able to emit `not_observable` or uncertainty rather than fabricate a score.
6. **Baselines:** compare simple per-target baselines (constant predictor, transparent DSP heuristic, and linear/ridge model; add a small tree only if justified) against one another. Keep each dimension independent.
7. **Evaluation:** report per-target error, calibration/coverage where applicable, abstention rate, subgroup performance by recipe family and confound, and confidence intervals across independent seeds. Include counterexample analysis. No single aggregate spatial score.
8. **Reproducibility and safety:** pin dependencies, record exact commands and seeds, keep generated WAVs/stems local and transient, and commit only code, schemas, split audits, and aggregate metrics. Never upload raw audio or stems.

## First run scope

Start with a narrow supervised baseline for directly measurable synthetic renderer settings: base pan, movement excursion, and the synthetic stereo-width transform. Keep movement cycles as a nuisance variable until an independently tested temporal-frequency feature exists. Treat these as renderer-setting recovery tasks, not perceptual placement, movement, or width judgments. The initial parameter-sweep builder uses one source per scene to reduce source-interaction confounds.

Use only audio-derived measurements as predictive inputs. Generator configurations and manifests may supply targets and audit metadata, but must never enter the feature matrix. Compare learned predictions against transparent signal baselines to establish whether a learned model adds value.

Keep depth, ambience, and perceptual source separation as explicit abstention targets in this first run. They may be added only after suitable independent measurements and validation exist.

## Go/no-go decision

Do not fit a model merely because the parameter-sweep tests pass. Start the first small training run only when:
- a rendered local corpus has been generated from a clean checkout and its manifest/audit revalidated;
- feature extraction is deterministic, versioned, and excludes configuration/identity leakage;
- near-duplicate and partition policy is documented and tested;
- target distributions and rendered-signal coverage are inspected;
- baseline and evaluation scripts reproduce results from a clean checkout;
- depth, ambience, and source-separation abstention is enforced.

The first run should be small, logged, and easy to discard. A successful synthetic run earns permission to design a human listening validation—not to claim real-world accuracy or integrate into Psychic.

## Outputs to retain

- Versioned dataset and feature schemas (metadata only)
- Generator and extractor versions
- Split manifest and leakage audit
- Training configuration and deterministic seeds
- Per-target evaluation, coverage, and abstention reports
- Model weights only if they are reproducible and useful; never include generated audio/stems
