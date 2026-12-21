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


## Paired envelope counterfactual results

- Workflow: Spatial Envelope Counterfactual run 2 (`50797035190`).
- Commit tested: `0d9673e12ee8b1ff2b519cd008bd1e73225a148f`.
- Dataset: 72 base scenes (24 each harmonic, noise, percussive), each transformed into flat, front-decay, and late-ramp variants.
- Pairing: every variant derives from the exact same rendered stereo scene. A shared per-sample gain is applied to left and right channels, preserving the underlying source waveform and spatial path; only temporal amplitude support changes.
- No model was fitted. Aggregate JSON only was retained; WAVs remained runner-local and ephemeral.
- Unit tests passed for exact flat identity, shared-channel ratio preservation (within PCM quantization), bounded profile gains, and late-ramp endpoints.

### Results

| Source kind | Profile | Median valid-window fraction | Median valid trajectory span | Median RMS p95/p05 range (dB) | Median absolute pan-std change vs flat |
|---|---|---:|---:|---:|---:|
| Harmonic | Flat | 1.00 | 1.00 | 10.60 | 0.00000 |
| Harmonic | Front decay | 0.65 | 0.65 | 25.43 | 0.01149 |
| Harmonic | Late ramp | 1.00 | 1.00 | 19.01 | 0.00063 |
| Noise | Flat | 1.00 | 1.00 | 14.31 | 0.00000 |
| Noise | Front decay | 0.65 | 0.65 | 26.22 | 0.00979 |
| Noise | Late ramp | 1.00 | 1.00 | 20.93 | 0.00065 |
| Percussive | Flat | 0.45 | 0.45 | 27.54 | 0.00000 |
| Percussive | Front decay | 0.30 | 0.30 | 25.28 | 0.00218 |
| Percussive | Late ramp | 0.60 | 0.60 | 27.44 | 0.00824 |

The pan-std column is the median of per-scene absolute changes from that scene's flat variant. The corresponding median absolute pan p90–p10 range changes were: harmonic 0.02930 (front decay) and 0.00067 (late ramp); noise 0.02232 and 0.00062; percussive 0.00570 and 0.02064. Median absolute total-variation changes were also non-zero: harmonic 0.07451/0.00971, noise 0.06979/0.00991, and percussive 0.02680/0.05681 (front decay/late ramp).

### Interpretation and decision

This is a strong controlled demonstration that temporal amplitude support can change the measured broadband movement features even when the constructed spatial trajectory is held exactly constant. Front decay reduces support for harmonic/noise scenes to 65% and percussive scenes to 30%; pan-trajectory feature changes are measurable under the same fixed movement construction. Late ramp affects percussive scenes more strongly than harmonic/noise scenes, illustrating source-envelope interaction.

This does **not** yet show that a model's prediction error changes by the same amount; no estimator was fitted in this experiment. Nor does it establish a perceptual relationship. It isolates a measurement mechanism: valid-window selection and trajectory summarization are sensitive to time-varying amplitude support.

1. Keep quality indicators separate from model inputs and avoid universal thresholds.
2. Next, evaluate the existing frozen movement estimator on these paired variants, with training and validation restricted to flat-profile scenes and test variants paired by base-scene ID. Report paired error deltas within each source recipe, and do not treat the three variants as independent observations.
3. Add a reciprocal control that matches temporal support across source recipes before comparing source-character effects.
4. Preserve abstention for insufficient or ambiguous trajectories; do not tune the estimator on the counterfactual test variants.

All conclusions remain synthetic measurement-mechanism evidence only, not human perceptual validation, calibrated confidence, or real-recording performance.


## Frozen estimator paired envelope evaluation

- Workflow: Spatial Envelope Counterfactual run 3 (`50799335869`).
- Commit tested: `e4ddb8f385cb29b7a20100f006b4c6ca6f50d94c`.
- Design: 30 scenes per source kind (harmonic, noise, percussive); per kind, 18 train, 6 validation, 6 untouched test scenes. Across all kinds: 54 training, 18 validation, 18 test base scenes.
- The existing confidence-weighted ridge movement estimator was fitted only on flat-profile training scenes. Silver proxy labels were generated from those same flat training features and used at the existing low weight. Validation was flat-only and was not used for model selection. Each untouched test base scene was evaluated as a paired flat, front-decay, and late-ramp variant.
- If a transformed scene lacked the existing minimum of three valid ILD windows, it was recorded as an abstention, not scored as zero error. No scene-level predictions or audio were retained; artifact contains aggregate JSON only.
- All counterfactual tests, frozen-estimator tests, and the complete paired audit passed.

### Paired test results (18 base scenes total; six per source kind)

| Envelope profile | Scored | Abstained | Median valid-window coverage | Movement MAE | Movement RMSE | Movement R² |
|---|---:|---:|---:|---:|---:|---:|
| Flat | 18 | 0 | 1.000 | 0.00876 | 0.01226 | 0.91550 |
| Front decay | 18 | 0 | 0.625 | 0.02292 | 0.02732 | 0.58069 |
| Late ramp | 18 | 0 | 1.000 | 0.01037 | 0.01358 | 0.89644 |

Paired absolute-error change versus flat:
- Front decay: median +0.01367, mean +0.01416; error increased in 13/18 scenes and decreased in 5/18.
- Late ramp: median +0.00449, mean +0.00160; error increased in 13/18 and decreased in 5/18.

### Source-kind breakdown

| Source kind | Flat MAE | Front-decay MAE | Late-ramp MAE |
|---|---:|---:|---:|
| Harmonic | 0.00563 | 0.01290 | 0.01102 |
| Noise | 0.00777 | 0.01634 | 0.00989 |
| Percussive | 0.01289 | 0.03952 | 0.01019 |

Percussive front-decay R² was -0.129 (six test scenes), compared with 0.823 on its flat variants. This is a concerning paired stress-test result, not a stable subgroup estimate.

### Interpretation and next decision

The frozen flat-trained estimator is materially less accurate on the front-decay variants in this seed: pooled MAE rises from 0.00876 to 0.02292, while median valid-window coverage falls from 1.00 to 0.625. The paired deltas show the effect within the exact same base scenes, so it cannot be explained by a different test-scene draw. Late-ramp has a much smaller pooled impact.

This is stronger evidence than the earlier feature-only counterfactual: the envelope manipulation changes the estimator's actual synthetic construction-setting error. It does not establish why every individual prediction changes, nor does it establish human-perceived movement or real-recording behavior. The test set is small (18 paired base scenes), with only six per source family, and all three profiles are transformations of the same base scenes.

Decision:
1. Do not change the production estimator or introduce fixed source-kind thresholds.
2. Repeat with an independent seed and larger paired test set before treating the front-decay effect as robust.
3. Explore a reliability/abstention challenger using only audio-derived support evidence, evaluated on untouched paired scenes; compare against the unchanged reference estimator.
4. Keep synthetic construction truth, DSP proxies, and future human-reviewed Gold strictly separate.

This remains synthetic renderer-setting evidence only. No human Gold is present; no calibrated confidence or real-recording performance is claimed.


### Independent frozen-estimator replication

- Workflow: Spatial Envelope Counterfactual run 4 (`50799888500`).
- Commit tested: `14264522c4b9bcb2fca193c50738ba2fe7dbab88`.
- Second seed: 161027, same 30 scenes per source kind and same flat-only train/validation plus paired held-out test protocol.
- Both seed reports retained as aggregate JSON only; no audio or per-scene predictions retained.

| Metric | Seed 61027 | Seed 161027 |
|---|---:|---:|
| Flat MAE | 0.00876 | 0.01198 |
| Front-decay MAE | 0.02292 | 0.01541 |
| Front-decay median valid-window coverage | 0.625 | 0.650 |
| Flat median valid-window coverage | 1.000 | 1.000 |
| Front-decay paired median absolute-error delta | +0.01367 | +0.00412 |
| Front-decay paired mean absolute-error delta | +0.01416 | +0.00343 |
| Front-decay scenes with increased error | 13/18 | 10/18 |

Source-kind MAE (flat -> front-decay):
- Seed 61027: harmonic 0.00563 -> 0.01290; noise 0.00777 -> 0.01634; percussive 0.01289 -> 0.03952.
- Seed 161027: harmonic 0.00787 -> 0.00869; noise 0.00865 -> 0.00801; percussive 0.01942 -> 0.02955.

Interpretation: both seeds show lower median coverage and higher pooled MAE under front decay, with positive paired median error deltas. The magnitude is seed-dependent, and the source-kind response is not uniform: percussive error rises in both replications; harmonic rises modestly in both; noise rises in one and slightly falls in the other. The percussive result is the most consistent subgroup signal, but only six paired test scenes per source kind per seed are available. No abstentions occurred in these small test samples, so the current minimum-window rule did not catch the degradation.

Decision update:
1. The front-decay envelope is now a replicated synthetic estimator stress case, not merely a feature-measurement counterexample.
2. Do not promote a universal coverage threshold or source-kind-specific threshold from these small samples.
3. Next build a conservative reliability challenger using a richer set of audio-only support indicators (coverage, span, within-scene level range, invalid-run length) and assess whether it can identify error-prone cases on independent held-out seeds without seeing source labels or generator settings. Compare selective risk/coverage against the unchanged reference estimator; abstain only when held-out evidence supports it.
4. Add further paired seeds and increase test scenes before considering any confidence calibration. Preserve the no-per-scene artifact policy.

All results remain synthetic renderer-setting evidence. No human Gold, perceptual validity, or real-recording generalization is established.


## Larger paired estimator replication (60 scenes per source kind)

- Workflow: Spatial Envelope Counterfactual run 6 (`50800848159`).
- Commit tested: `7f07864e6f37149e6419341743ca96c5a001310f`.
- Two independent seeds: 61027 and 161027.
- Each seed: 60 scenes per source kind, split per kind into 36 train, 12 validation, 12 untouched test. Totals: 108 train, 36 validation, 36 test base scenes per seed.
- Movement estimator remains trained only on flat-profile train scenes; validation is flat-only; each held-out test scene is evaluated under paired flat/front-decay/late-ramp transforms. No model selection uses test data. No abstentions occurred.
- Both seed experiments and their tests passed. Artifacts contain only aggregate JSON.

| Seed | Profile | Test MAE | RMSE | R² | Median valid-window coverage |
|---:|---|---:|---:|---:|---:|
| 61027 | Flat | 0.01138 | 0.01456 | 0.9180 | 1.000 |
| 61027 | Front decay | 0.01575 | 0.01959 | 0.8515 | 0.650 |
| 61027 | Late ramp | 0.01140 | 0.01404 | 0.9238 | 1.000 |
| 161027 | Flat | 0.01180 | 0.01524 | 0.8917 | 1.000 |
| 161027 | Front decay | 0.01706 | 0.02145 | 0.7857 | 0.650 |
| 161027 | Late ramp | 0.01367 | 0.01680 | 0.8685 | 0.975 |

Paired absolute-error deltas versus flat:
- Seed 61027 front decay: mean +0.00437, median +0.00670; error increased in 21/36 paired scenes.
- Seed 161027 front decay: mean +0.00526, median +0.00827; error increased in 21/36 paired scenes.
- Seed 61027 late ramp: mean +0.00002, median +0.00555; error increased in 21/36.
- Seed 161027 late ramp: mean +0.00187, median +0.00583; error increased in 23/36.

Source-kind MAE (flat -> front-decay):
- Seed 61027: harmonic 0.00777 -> 0.01210; noise 0.00883 -> 0.01237; percussive 0.01755 -> 0.02279.
- Seed 161027: harmonic 0.01086 -> 0.00860; noise 0.00966 -> 0.01385; percussive 0.01487 -> 0.02873.

Interpretation: with twice the per-source sample size of the first paired study, both independent seeds again show front-decay coverage falling from 1.00 to 0.65 and pooled MAE rising. The paired median error delta is positive in both seeds and errors rise in 21 of 36 scenes in each. The source-specific effect remains heterogeneous: percussive and noise worsen in both seeds, while harmonic improves slightly in the second seed. This reinforces that a pooled support indicator cannot be assumed to explain every source family.

Late-ramp pooled mean error change is small, but the paired median is positive and more than half the scenes worsen. Means can hide heterogeneous per-scene effects; do not infer that late ramp is harmless.

Decision:
1. The front-decay stress effect is replicated across two independent seeds and a larger paired test set.
2. Do not deploy fixed thresholds, source labels, or automatic correction from this evidence.
3. Next add post-fit associations between absolute error and the available audio-only support indicators (coverage, valid span, within-scene RMS range, invalid-run length), both pooled and within source-kind strata. These remain diagnostics; only then consider a validation-fitted reliability challenger tested on independent held-out scenes.
4. Preserve the unchanged reference estimator and report selective risk/coverage before any abstention policy is promoted.

Scope remains synthetic renderer-setting recovery only. No human perceptual labels, calibrated confidence, or real-recording generalization is established.


## Paired test support–error associations

- Workflow: Spatial Envelope Counterfactual run 8 (`50801905863`).
- Commit tested: `c481a52d0c10e763de3e6ce3ab009cf1a5ea0cf9`.
- Two independent seeds, each with 36 paired held-out test base scenes (12 per source kind).
- Added post-fit Pearson and Spearman associations between absolute movement-setting error and four audio-only support diagnostics: valid-window fraction, valid trajectory span fraction, valid-window RMS p95/p05 range, and longest invalid run. Diagnostics are reported pooled and within source kind. They do not enter either estimator, and no thresholds or confidence scores are fitted.

### Front-decay support associations

| Seed | Scope | Coverage vs absolute error (Pearson / Spearman) | RMS range vs absolute error (Pearson / Spearman) |
|---:|---|---:|---:|
| 61027 | Pooled | -0.419 / -0.210 | -0.140 / -0.037 |
| 161027 | Pooled | -0.629 / -0.495 | -0.118 / -0.360 |

The pooled coverage relationship repeats in both seeds. However, within-source results are not consistent and often undefined because coverage is constant within a source/profile group (for example, harmonic scenes often retain full coverage). Where there is variance, associations are weak or change direction. RMS-range associations are also inconsistent: the percussive front-decay group has a strong positive association in seed 61027 (Pearson +0.657) but a weak negative association in seed 161027 (Pearson -0.110). This is not a stable within-source reliability law.

### Decision

The support indicators can flag broad population-level shifts in these controlled experiments, but pooled correlations are not sufficient to predict which individual scenes will fail, and source-stratified associations are too sparse/unstable. The invalid-run and coverage/span diagnostics are also partly redundant in this fixed-duration setup.

Do not fit or deploy a reliability predictor yet. Next, run a within-source envelope dose-response experiment with several decay strengths applied to the same base scenes. Measure whether coverage, span, RMS range, and invalid-run indicators change monotonically with estimator error inside each source family, and repeat across independent seeds. Only indicators that show stable within-source dose-response should be candidates for a validation-fitted reliability challenger. Keep all indicators report-only until that evidence exists.


## Dose-response stress test exposed an unbounded feature

- Workflow: Spatial Envelope Counterfactual run 11 (`50802881308`).
- Commit tested: `b4d22798c52725004c63715ed87c001126d9bf66`.
- The six-profile experiment included flat, four exponential decay strengths (1.5, 3, 6, 9), and late ramp, with 60 scenes per source kind and two independent seeds.
- The strongest decay produced catastrophic movement-estimator errors: pooled MAE approximately 314,837 (seed 61027) and 364,085 (seed 161027), almost entirely driven by percussive scenes (MAE approximately 944,511 and 1,092,254 respectively). Median valid-window coverage was 0.45.
- Inspection identified an unbounded feature candidate: `content_transient_ratio` was computed as RMS p95 divided by RMS p50 with a denominator floor of `1e-12`. Strongly decayed percussive audio can have a zero/near-zero median frame, making this ratio enormous and destabilizing standardized ridge inference. This is a feature-numerics failure, not evidence that the target itself is inherently unpredictable at that magnitude.

### Corrective change

- `content_transient_ratio` now uses a one-PCM16-LSB denominator floor (`1/32768`) and `log1p` compression. Given normalized PCM16 samples, the descriptor is bounded above by `log1p(32768)`.
- Feature schema is bumped from `0.5.0` to `0.6.0`; old feature matrices are not schema-compatible and must not be mixed.
- Added a regression test applying strong decay to a percussive scene and checking the transient descriptor and feature vector remain bounded.
- Added a paired-estimator regression guard that rejects a catastrophic strong-decay MAE.
- This is a measurement-feature robustness correction only. It does not introduce clipping of model predictions, source labels, confidence thresholds, or production behavior.

The graded dose-response experiment must be rerun on schema 0.6.0 before interpreting decay-strength trends. The prior extreme result is retained as the bug-discovery evidence, not as a valid estimator-performance score.


## Graded envelope dose response after transient-feature correction

- Workflow: Spatial Envelope Counterfactual run 13 (`50804160559`), commit `44a919fa751f6e5466c148d7db73b2afa7674da2`.
- Two independent seeds (61027, 161027), 60 scenes per source kind per seed; 36 paired held-out base scenes per seed (12 per source family).
- Feature schema 0.6.0 with bounded/log-compressed transient ratio. Counterfactual tests, paired-estimator tests, both seed audits, and metadata-only artifact retention all passed.
- The existing Gold/Silver synthetic training workflow run 105 (`50804160596`) also passed all steps, including the original full-range benchmark and stress diagnostics. Broad CI run 1943 was cancelled before jobs executed; it is not counted as a pass and must be rerun on the latest commit.

### Held-out movement-setting metrics

| Envelope | Seed 61027 MAE | Seed 161027 MAE | Seed 61027 R² | Seed 161027 R² |
|---|---:|---:|---:|---:|
| Flat | 0.01138 | 0.01180 | 0.918 | 0.892 |
| Mild decay (1.5) | 0.01118 | 0.00915 | 0.918 | 0.923 |
| Moderate decay (3) | 0.01353 | 0.01040 | 0.902 | 0.913 |
| Front decay (6) | 0.01385 | 0.01138 | 0.903 | 0.907 |
| Strong decay (9) | 0.01574 | 0.01659 | 0.870 | 0.775 |
| Late ramp | 0.01152 | 0.01384 | 0.922 | 0.867 |

Median valid-window coverage by dose was consistent across seeds: flat 1.00, mild 0.95, moderate 0.90 (0.875 in seed 161027), front 0.65, strong 0.45. Strong decay increased pooled MAE versus flat in both seeds (+0.00436 and +0.00479), and errors rose in 28/36 and 25/36 paired scenes. The strongest dose is therefore a repeatable synthetic stress condition. Moderate/front dose effects are not consistent enough to support a monotonic error model; mild decay can even improve aggregate metrics.

Source-specific results remain heterogeneous. In the strongest decay condition, seed 61027 MAE by source kind was harmonic 0.01394, noise 0.01738, percussive 0.01588; seed 161027 was harmonic 0.02097, noise 0.01806, percussive 0.01075. The hardest source family is not stable across seeds.

### Reliability interpretation

- Coverage tracks the envelope dose by construction, but the association between coverage and individual absolute error is not stable across source kinds or seeds.
- In the strong-decay pooled groups, coverage/error Pearson associations were moderately negative (approximately -0.48 in seed 61027 and -0.22 in seed 161027); within-source associations were weak, unstable, or undefined due to constant coverage within some groups.
- No scenes abstained under the current minimum-window rule, even at strong decay. This shows the current gate is insufficient for this synthetic stress case, but does not identify a safe replacement threshold.
- The feature-numerics fix eliminated the prior catastrophic prediction magnitudes; the corrected model remains within a plausible renderer-setting range. This is a software robustness result, not proof of calibrated uncertainty.

Decision:
1. Keep the feature schema 0.6.0 correction.
2. Do not add a coverage threshold, learned confidence score, or source-specific policy from these results.
3. A future reliability challenger must be evaluated on larger, independently generated held-out scenes, with selective-risk/coverage curves and explicit false-abstention cost. Its inputs must remain audio-only and source-label-free.
4. Retain the reference estimator unchanged until a challenger beats it on predeclared held-out risk/coverage gates.
5. Next prioritize broader condition generalization and validation of the movement target itself. Current labels remain renderer movement settings; there is no human perceptual Gold and no real-recording evidence.

These results are synthetic renderer-setting recovery only.


## Latest full-range baseline and stress benchmark

- Workflow rerun: Spatial Synthetic Gold/Silver Learning run 141 (50819807932); all experiment stages completed successfully, including synthetic tests, rendering, audio-only feature extraction, tiered fit, independent full-range replications, movement-region holdout, controlled movement isolation, calibration transfer, nuisance ablations, and condition-aware interaction comparison.
- Feature schema: 0.6.0. Human Gold remains absent; all evaluation partitions use synthetic construction truth. Silver DSP proxies remain training-only.
- The artifact contains aggregate metadata and metrics only. Procedural audio and extracted features were temporary runner-local data.

| Dataset | Pan-setting test R² / MAE | Movement-setting test R² / MAE | Width-setting test R² / MAE |
|---|---:|---:|---:|
| Standard full-range | 0.82394 / 0.12609 | 0.73396 / 0.02712 | 0.39862 / 0.16901 |
| Independent seed +100000 | 0.85001 / 0.14289 | 0.73762 / 0.02784 | 0.45266 / 0.16630 |
| Independent seed +200000 | 0.83494 / 0.13475 | 0.72377 / 0.02607 | 0.47604 / 0.16207 |

The full-range movement result is reasonably repeatable within this renderer: R² 0.724–0.738 and MAE 0.0261–0.0278 across the three test sets. It remains synthetic construction recovery only.

The separate movement-region extrapolation stress test remains a severe failure: R² -23.3633 and MAE 0.06913. The controlled single-source isolation movement test gives R² 0.21318 and MAE 0.01337. The isolation test's restricted conditions are not representative of the mixed-condition benchmark. These results reinforce that the model does not generalize to unseen movement ranges and that condition changes materially affect its estimates.

### Decision

Keep the existing tiered ridge as the reference model; do not promote the one-feature affine comparator or the condition-aware interaction model. Do not describe the full-range score as perceptual spatial accuracy. The movement-region holdout remains a known extrapolation failure. Depth, ambience, and perceptual source separation remain unvalidated; human-reviewed Gold is absent.

Broad CI run 2010 on code commit 407e3424c17cae7249406cebc0392a7cf99a2a17 passed Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation/tests, and model dataset contract validation. macOS was skipped by workflow configuration and is not counted as a pass. This CI run predates the documentation-only evidence commits that follow it.
