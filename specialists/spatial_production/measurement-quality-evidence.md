# Spatial measurement-quality audit evidence

## Experiment

- Workflow: Spatial Measurement Quality Audit run 3.
- Commit tested: `5fd9c5259faba8c333db2a924b89fa253ee83d4a`.
- Dataset: 500 procedural single-source scenes; 300 train, 100 validation, 100 test.
- Rendered WAVs remained in the runner's temporary directory. The artifact contains only one aggregate JSON report.
- Unit tests passed, including coverage accounting, bounded trajectory span, report-only grouping, and path traversal rejection.
- No quality thresholds were calibrated. These values are descriptive support indicators, not perceptual confidence scores or model inputs.

## Findings

| Group | Scenes | Median valid-window fraction | 5th percentile | Median valid trajectory span |
|---|---:|---:|---:|---:|
| All | 500 | 0.9565 | 0.3636 | 0.9923 |
| Harmonic | 178 | 1.0000 | 0.9444 | 1.0000 |
| Noise | 159 | 1.0000 | 0.9412 | 1.0000 |
| Percussive | 163 | 0.4286 | 0.3478 | 0.4391 |

All 500 scenes met the current mechanical minimum of three valid windows. That minimum is not a sufficient quality criterion: percussive scenes typically provide valid ILD support for less than half of the scene, despite passing the three-window check.

The median valid-window RMS p95/p05 range was 27.48 dB for percussive scenes, compared with 12.32 dB for harmonic and 14.10 dB for noise scenes. This is consistent with the generator's decaying percussive envelope and explains why the relative-energy gate removes much more of those trajectories.

Split-level summaries are broadly similar, so the effect is not isolated to one partition. Stereo-width and source-level bands show less separation than source recipe in this particular sweep.

## Decision

1. Do not use the current three-valid-window rule as a calibrated reliability gate.
2. Preserve quality indicators as report-only diagnostics. Do not feed them into the estimator or use arbitrary cutoffs to suppress predictions.
3. Next, test whether movement-setting residuals increase as valid-window coverage falls, using a predeclared analysis and untouched test scenes. This can establish synthetic association, not perceptual confidence.
4. Keep source recipe, width, and level strata out of model inputs. They may be used only for audit and subgroup analysis.
5. Add controlled multi-source and width counterfactuals before proposing another movement model.

## Verification

- Spatial Measurement Quality Audit run 3: successful, including unit tests, rendering, report generation, and metadata-only artifact upload.
- Broad CI run 1892 on commit `5fd9c5259faba8c333db2a924b89fa253ee83d4a`: Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation/tests, and model dataset contract validation all passed. macOS was skipped by workflow configuration and is not counted as a pass.
- The subsequent multi-source ambiguity probe workflow run 1 also succeeded, including its tests and metadata-only report.
- Spatial Synthetic Gold/Silver Learning run 80 and the newer run 83 were still running when this note was updated. Broad CI run 1897 was also running on the newer multi-source test commit. Do not treat those later commits as fully verified until their runs complete.

## Held-out quality–error association follow-up

- Workflow: Spatial Quality–Error Audit run 1 (50790427746).
- Commit tested: cbd43f01aebdf08872be9d02b179a1bca1afd9c5.
- Model: existing confidence-weighted ridge movement estimator, fitted on training rows only.
- Audit: 100 untouched synthetic test scenes; quality metrics were measured after prediction and excluded from model inputs.
- Artifact: aggregate JSON only; no per-scene records, WAVs, feature matrices, or manifests retained.

### Results

Held-out movement-setting metrics: MAE 0.02715, RMSE 0.03454, R² 0.73311.

| Coverage quartile | Scenes | Mean absolute error | Median absolute error |
|---|---:|---:|---:|
| Q1, lowest coverage | 25 | 0.03877 | 0.03348 |
| Q2 | 25 | 0.02674 | 0.02389 |
| Q3 | 25 | 0.01995 | 0.02090 |
| Q4, full coverage | 25 | 0.02315 | 0.02187 |

Absolute error associations:
- Valid-window fraction: Pearson -0.4260; Spearman -0.2867.
- Valid trajectory-span fraction: Pearson -0.4299; Spearman -0.2873.
- Valid-window RMS p95/p05 range: Pearson +0.4167; Spearman +0.3691.

By source recipe, percussive scenes (37) had median coverage 0.4286 and mean absolute error 0.03915. Harmonic (32) and noise (31) scenes had median coverage 1.0 and mean absolute errors 0.02086 and 0.01933 respectively.

### Interpretation and decision

The held-out results support a useful but limited engineering conclusion: poor temporal support and strongly varying within-scene signal level are associated with higher synthetic movement-setting error. The percussive subgroup is a particularly clear warning case. The quartile relationship is not perfectly monotonic (the full-coverage quartile is slightly worse than Q3), and this is one generated test set.

Therefore:
1. Keep coverage/span/level-variation metrics as post-fit diagnostics; do not add them to model inputs.
2. Do not convert these correlations into confidence scores or hard rejection thresholds yet.
3. Do not change the current three-valid-window mechanical minimum on the strength of this audit alone.
4. Next, test whether the association replicates across independent seed offsets and controlled envelope/content counterfactuals. Predeclare the analysis and keep the test partitions untouched.
5. Continue treating percussive and multi-source movement estimates as ambiguity-prone; abstention remains preferable to overconfident interpretation.

This is synthetic construction-setting recovery evidence only. It does not establish perceptual validity, calibrated confidence, or performance on real recordings.

## Latest verification

- Spatial Quality–Error Audit run 1 (50790427746): successful.
- Broad CI run 50790427376 on the same commit: Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation, and model dataset contract validation all passed. macOS was skipped by workflow configuration and is not counted as a pass.
## Independent-seed quality–error replications

- Workflow: Spatial Quality Error Association Audit run 4 (`50793782052`).
- Commit: `95e42528d026346f7266fe5eb5520bfc54a0806b`.
- Two independent full-range procedural datasets, each 300 train / 100 validation / 100 untouched test scenes; seed offsets 100000 and 200000.
- Both matrix jobs completed successfully. Each retained only aggregate JSON metadata; generated audio and features remained in runner-local temporary directories.
- Both audits fit the same confidence-weighted ridge reference on training data only. Quality indicators remained post-fit audit-only measurements.

| Seed offset | Test MAE | Test R² | Coverage/error Pearson | Coverage/error Spearman | RMS-range/error Pearson |
|---:|---:|---:|---:|---:|---:|
| 100000 | 0.02795 | 0.73627 | -0.21931 | -0.23646 | +0.18903 |
| 200000 | 0.02606 | 0.72406 | -0.32098 | -0.27536 | +0.31266 |

Both independent replications show lower error with greater valid-window coverage and trajectory span, and higher error with greater within-scene RMS range. This repeats the direction of the original seed-set association, although effect size varies. Coverage quartiles also show the lowest-coverage group with the largest mean absolute error in both replications; the top two quartiles are not strictly monotonic in the second replication.

Percussive scenes remain the clearest synthetic subgroup warning: median coverage was 0.4286 and 0.4444, with mean absolute errors 0.03366 and 0.03523, respectively. Harmonic and noise subgroup errors were lower in both runs.

### Decision

Treat valid-window coverage and trajectory span as repeatable *risk indicators* for synthetic movement-setting estimation, not calibrated confidence. Do not yet implement a universal numeric threshold, automatic rejection rule, or model input from these values. The association is moderate, not deterministic; full coverage does not guarantee low error. Continue to preserve abstention and expose quality diagnostics as separate evidence. Next, test controlled envelope/content counterfactuals and multi-source mixtures to distinguish low temporal support from source-character and mixture confounds.

### Cross-platform verification on this commit

Broad CI run `50793782200` completed: Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation/tests, and model dataset contract validation all passed. macOS was skipped by workflow configuration and is not counted as a pass.

## Within-source quality–error replication

- Workflow: Spatial Quality Error Association Audit run 6 (`50794545871`).
- Commit tested: `2e38984e097e15277ee16edfb5ef9234a1655246`.
- Two independent full-range seed offsets (100000 and 200000); each audit used 300 train / 100 validation / 100 untouched test scenes.
- The existing confidence-weighted ridge movement estimator was fitted on training data only. Quality indicators remained post-fit diagnostics, not model inputs. Source-kind strata were used only for reporting.
- Both matrix jobs, audit tests, rendering, feature extraction, and metadata-only report retention completed successfully. No per-scene records or audio/features were retained in artifacts.

### Pooled results

| Seed offset | Test MAE | Test R² | Coverage/error Pearson | Coverage/error Spearman | Trajectory-span/error Pearson | RMS-range/error Pearson |
|---:|---:|---:|---:|---:|---:|---:|
| 100000 | 0.02795 | 0.73627 | -0.21931 | -0.23646 | -0.22069 | +0.18903 |
| 200000 | 0.02606 | 0.72406 | -0.32098 | -0.27536 | -0.31972 | +0.31266 |

The pooled association repeats in both independent seed sets: lower valid-window coverage and shorter valid trajectory span tend to accompany larger synthetic movement-setting errors. Greater within-scene RMS range also tends to accompany larger error.

### Within-source results

| Seed | Source kind | Scenes | Coverage/error Pearson | Coverage/error Spearman | Trajectory-span/error Pearson |
|---:|---|---:|---:|---:|---:|
| 100000 | Harmonic | 29 | -0.07485 | +0.03338 | +0.02331 |
| 100000 | Noise | 33 | -0.04343 | -0.06768 | -0.19077 |
| 100000 | Percussive | 38 | +0.01006 | +0.02715 | -0.00395 |
| 200000 | Harmonic | 29 | -0.26596 | -0.25806 | -0.25243 |
| 200000 | Noise | 39 | +0.02844 | +0.09334 | +0.08199 |
| 200000 | Percussive | 32 | -0.21681 | -0.22486 | -0.22505 |

Within-source RMS-range associations were also inconsistent in direction across source families and seeds. Subgroup sample sizes are only 29–39, so these estimates are exploratory and imprecise.

### Interpretation and decision

The pooled relationship is reproducible, but the within-source associations are not. Harmonic coverage associations are weak in the first seed and moderately negative in the second; noise associations are weak and change direction; percussive associations are near zero in the first seed and moderately negative in the second. Therefore the pooled association cannot yet be treated as a source-independent signal-quality law. Source recipe and signal support are entangled in the current synthetic generator.

1. Do not implement a universal coverage threshold, calibrated confidence score, or automatic rejection rule.
2. Keep coverage, trajectory span, and within-scene level variation as report-only diagnostics.
3. Do not add these quality indicators or source-kind labels as model inputs.
4. Next experiment should use controlled within-source envelope/content counterfactuals, changing temporal support while holding source recipe and movement construction constant, plus reciprocal controls that change source character while matching support. Predeclare the analysis and preserve untouched test scenes.
5. Continue to abstain on ambiguous movement estimates; do not increase regression complexity to compensate for measurement confounds.

These are synthetic construction-setting results only. They do not establish perceptual validity, calibrated confidence, or real-recording performance.

### Verification on this commit

- Spatial Quality Error Association Audit run `50794545871`: both seed jobs successful.
- Spatial Synthetic Gold/Silver Learning run `50794545949`: full benchmark successful, including full-range replications, movement-region holdout, controlled isolation, calibration transfer, nuisance ablations, and condition-aware interaction comparison.
- Broad CI run `50794545939`: Linux, Windows, Android NDK, Flutter FFI, and model dataset contract all passed. macOS was skipped by workflow configuration and is not counted as a pass.
