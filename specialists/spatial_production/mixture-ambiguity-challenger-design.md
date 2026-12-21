# Audio-only multi-source ambiguity challenger

## Purpose

The single-source spatial movement estimator produced repeatable false movement estimates on separated stationary two-source mixtures. Before building a mixture movement model, Psychic needs evidence about whether the available stereo feature set can distinguish some mixture conditions from single-source conditions, and how often such a detector would falsely reject valid single-source scenes.

This is a research-only binary source-count discrimination experiment. Synthetic source-count construction labels supervise the experiment; source count and renderer metadata are never model inputs. A positive result would not establish perceptual source separation or real-recording source-count accuracy.

## Paired counterfactual design

Each scenario renders two WAVs from matched construction settings:
- a single-source control containing the primary source;
- a two-source mixture containing that same primary source plus a secondary source.

The primary source seed, source recipe, pan, movement, width, sample rate and duration are matched within each pair. The mixture adds a second procedural source. Audio-only features from the existing versioned extractor are the only model inputs. Construction source count is the binary training/evaluation label only.

The current first experiment uses:
- training and validation source families: harmonic and noise;
- held-out source-family test: percussive primary sources with harmonic/noise secondary sources;
- held-out acoustic-condition test: changed pan separation, width, movement, and near-overlapping source-frequency offsets;
- independent seed-offset replication;
- standardized ridge binary score, with a threshold selected on validation by maximum balanced accuracy (ties prefer the threshold nearest 0.5);
- held-out reporting of ROC AUC, balanced accuracy, mixture recall/miss rate, single-source specificity/false-alarm rate, precision, and condition-stratified confusion counts.

Test scenes never select features, weights, or threshold. All WAVs are temporary and deleted. Only aggregate metadata reports are retained.

## Limitations and safeguards

- Equal per-source gains are used by the current renderer path; robustness to source-relative level is not tested.
- Procedural source families are not recordings and do not represent real-world source diversity.
- A two-source construction label is not a human perceptual source-count label.
- Stereo observations can be non-identifiable: different physical/source constructions can yield similar aggregate features.
- The detector score is not a probability; no probability calibration is claimed.
- Validation threshold is a research operating point, not a production threshold.
- No automatic abstention, mixture classification, source separation, or movement-policy change is enabled.
- Human Gold is absent; all results are synthetic construction discrimination only.

## Decision gates

1. Unit tests and the dedicated workflow must pass.
2. Both independent seed runs must report held-out performance and both error types.
3. Source-family and acoustic-condition transfer must be assessed separately; a strong aggregate score cannot hide a failed subgroup.
4. A future challenger must add relative-level and more varied overlap tests before any operational threshold is considered.
5. A candidate may remain report-only even if it performs well; production integration requires independent evidence and explicit selective-risk/false-abstention analysis.

## Status

Implementation is committed on `research/psychoacoustic-foundation`. Dedicated workflow execution and evidence review are pending.
