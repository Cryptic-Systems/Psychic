# First experimental learning run: readiness and protocol

## Purpose

The first run is an engineering experiment: determine whether a small, interpretable model can recover selected **synthetic construction attributes** from generated audio measurements. It is not a model of human perception, a real-music benchmark, or a deployable Psychic specialist.

## Current readiness

The catalogue currently has 31 scenarios × 3 seeds = 93 scene records. This is valuable for controlled tests, but it is too small and too scenario-template-bound to support a credible generalization claim. The dedicated recipe-family holdout currently has only one canonical scenario per family. Do not treat it as a robust unseen-family evaluation.

No trained model, training dataset, model card, or inference adapter exists yet.

## Gates before training

1. **Dataset expansion:** add a reproducible parameter-sweep generator with many independently sampled configurations, not merely more copies of the 31 templates. Record generator version, full configuration, deterministic seed, and target semantics for every scene.
2. **Leakage-resistant splits:** split by complete generation configuration/scene family before feature extraction. Keep near-duplicate parameterizations and paired controls in one partition. Reserve independent seed ranges and parameter regions for validation/test. Do not randomly split windows from the same render across partitions.
3. **Target contract:** define one target per dimension with explicit units and observability. Construction parameters may be targets only when their mapping to the rendered signal is direct and documented. Never convert them into perceptual labels.
4. **Feature contract:** version a deterministic feature extractor. Document sample rate, windowing, channel handling, normalization, and missing/invalid feature behavior. Do not feed manifests or file names into the model as predictive features.
5. **Abstention contract:** depth, ambience, and source separation must remain unavailable when the input evidence cannot support them. A model must be able to emit `not_observable` or uncertainty rather than fabricate a score.
6. **Baselines:** compare simple per-target baselines (constant predictor, linear/ridge model, and a small tree model if dependencies are justified) against the existing DSP measurements. Keep each dimension independent.
7. **Evaluation:** report per-dimension error, calibration/coverage where applicable, abstention rate, subgroup performance by recipe family and confound, and confidence intervals across independent seeds. Include counterexample analysis. No single aggregate spatial score.
8. **Reproducibility and safety:** pin dependencies, record exact commands and seeds, keep generated WAVs/stems local and transient, and commit only code, schemas, and aggregate metrics. Never upload raw audio or stems.

## First run scope

Start with a narrow supervised baseline for the directly measurable synthetic attributes, such as the generator's applied static pan and movement trajectory settings, plus carefully defined stereo-width transform settings. Treat these as renderer-setting recovery tasks, not perceptual placement, movement, or width judgments.

Keep depth, ambience, and perceptual source separation as explicit abstention targets in this first run. They may be added only after suitable independent measurements and validation exist. Compare against transparent DSP heuristics; the learned model must demonstrate value beyond simply re-encoding an obvious generator parameter.

## Go/no-go decision

Start the first training run only when gates 1–5 are implemented and tested, the split audit shows no shared render/configuration leakage, and a baseline evaluation script can reproduce the same results from a clean checkout. The first run should be small, logged, and easy to discard. A successful synthetic run earns permission to design a human listening validation—not to claim real-world accuracy or integrate into Psychic.

## Outputs to retain

- Versioned dataset and feature schemas (metadata only)
- Generator and extractor versions
- Split manifest and leakage audit
- Training configuration and deterministic seeds
- Per-dimension evaluation and abstention reports
- Model weights only if they are reproducible and useful; never include generated audio/stems
