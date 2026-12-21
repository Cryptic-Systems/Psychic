# Audio-only multi-source ambiguity challenger

## Purpose

The single-source spatial movement estimator produced repeatable false movement estimates on separated stationary two-source mixtures. Before building a mixture movement model, Psychic needs evidence about whether the available stereo feature set can distinguish some mixture conditions from single-source conditions, and how often such a detector would falsely reject valid single-source scenes.

This is a research-only binary source-count discrimination experiment. Synthetic source-count construction labels supervise the experiment; source count and renderer metadata are never model inputs. A positive result would not establish perceptual source separation or real-recording source-count accuracy.

## Paired counterfactual design

Each scenario renders two WAVs from matched construction settings:
- a single-source control containing the primary source;
- a two-source mixture containing that same primary source plus a secondary source.

The primary source seed, source recipe, pan, movement, width, sample rate and duration are matched within each pair. The mixture adds a second procedural source. Audio-only features from the existing versioned extractor are the only model inputs. Construction source count is the binary training/evaluation label only.

The first experiment uses:
- training and validation source families: harmonic and noise;
- held-out source-family test: percussive primary sources with harmonic/noise secondary sources;
- held-out acoustic-condition test: changed pan separation, width, movement, and near-overlapping source-frequency offsets;
- independent seed-offset replication;
- standardized ridge binary score, with a threshold selected on validation by maximum balanced accuracy (ties prefer the threshold nearest 0.5);
- held-out reporting of ROC AUC, balanced accuracy, mixture recall/miss rate, single-source specificity/false-alarm rate, precision, and condition-stratified confusion counts.

Test scenes never select features, weights, or threshold. All WAVs are temporary and deleted. Only aggregate metadata reports are retained.

## Completed first experiment and independent replication

Dedicated workflow run 1 completed successfully. Unit tests, the primary held-out experiment, the independent seed-offset replication, aggregate reporting, and metadata-only artifact retention all passed. The reports contain 48 paired scenarios (96 examples) in each held-out test condition per run, with 48 single-source and 48 mixture examples.

Validation was perfect in both seed sets (balanced accuracy 1.0, ROC AUC 1.0) and selected threshold 0.5. This did not transfer reliably:

| Held-out condition | Seed set | ROC AUC | Balanced accuracy at validation threshold | Single-source false-alarm rate | Mixture miss rate |
|---|---|---:|---:|---:|---:|
| Unseen percussive source family | Primary | 0.1185 | 0.4896 | 1.000 | 0.0208 |
| Unseen percussive source family | Independent 100k | 1.0000 | 0.7500 | 0.000 | 0.500 |
| Held-out overlap/width/pan conditions | Primary | 1.0000 | 0.5000 | 1.000 | 0.000 |
| Held-out overlap/width/pan conditions | Independent 100k | 1.0000 | 0.7500 | 0.500 | 0.000 |

The source-family test is especially revealing: its AUC reverses from 0.1185 to 1.0 across independent seeds. Even where ranking is strong, the validation-selected 0.5 threshold has substantial domain-shift errors. In the held-out acoustic test, the detector ranks the two classes perfectly in both runs, yet labels half or all single-source scenes as mixtures at the selected threshold.

### Interpretation and decision

This challenger is not suitable as a mixture detector, a confidence estimator, or an abstention gate. Perfect validation scores were misleading. The current feature/model combination is highly condition-sensitive; the observed source-family reversal and threshold transfer failure are incompatible with production use.

Do not enable automatic mixture classification or abstention. Do not pass this score into the movement estimator as confidence. Keep the model research-only and preserve the existing explicit mixture ambiguity state.

The experiment has also clarified the next improvement: the renderer's equal per-source gains leave a major nuisance factor untested. Add controlled per-source relative-level variation, and train/validate across source-family and acoustic-condition diversity rather than relying on one validation threshold. Then repeat independent held-out tests and report both ranking and threshold-transfer behavior. Any future threshold must be assessed for false abstention cost and calibration drift; do not assume AUC alone is sufficient.

## Limitations and safeguards

- Equal per-source gains are used by this first detector experiment; robustness to source-relative level is not tested yet.
- Procedural source families are not recordings and do not represent real-world source diversity.
- A two-source construction label is not a human perceptual source-count label.
- Stereo observations can be non-identifiable: different physical/source constructions can yield similar aggregate features.
- The detector score is not a probability; no probability calibration is claimed.
- Validation threshold is a research operating point, not a production threshold.
- No automatic abstention, mixture classification, source separation, or movement-policy change is enabled.
- Human Gold is absent; all results are synthetic construction discrimination only.

## Decision gates

1. Unit tests and the dedicated workflow must pass.
2. Independent seed runs must report held-out performance and both error types.
3. Source-family and acoustic-condition transfer must be assessed separately; a strong aggregate score cannot hide a failed subgroup.
4. Relative source levels and broader overlap/content variation must be included before any operational threshold is considered.
5. A candidate may remain report-only even if it performs well; production integration requires independent evidence and explicit selective-risk/false-abstention analysis.

## Status

The initial implementation and research evidence are committed on `research/psychoacoustic-foundation`. The dedicated workflow passed. Broad repository CI is checked separately; this experiment alone does not qualify the detector for production.


## Follow-up improvement: relative source-level counterfactuals

The first detector experiment used equal per-source gains. Its held-out threshold transfer and source-family behavior failed, so the next iteration expands the renderer rather than treating the first detector score as useful confidence.

Generator v0.5.0 adds optional `source_level_offsets_db` per source, bounded to [-60, 24] dB relative to the scene's base source level. Per-source gains are applied before summation, while a shared scene peak scale preserves their relative balance. The source-reference exporter now applies the same per-source gains and honors explicit `source_seed`, so references reconstruct the same dry mix. Generator and source-reference tests cover metadata, bounds, and reconstruction.

The detector challenger now:
- varies secondary-source offsets from -12 to +6 dB during training and validation;
- tests unseen extremes (-24, -18, +12, +18 dB) in a separate held-out condition;
- also includes relative-level variation in the unseen-source-family and held-out acoustic-condition tests;
- reports false alarms and missed mixtures by secondary-source level, in addition to aggregate and condition-level results.

## Relative-level follow-up results

Dedicated workflow run 9 completed successfully with primary and independent seed-offset reports. Both validation sets were perfect (AUC and balanced accuracy 1.0; selected research threshold 0.5). The held-out results were mixed:

| Held-out condition | Seed set | ROC AUC | Balanced accuracy | Single-source false-alarm rate | Mixture miss rate |
|---|---|---:|---:|---:|---:|
| Relative-level extremes | Primary | 1.000 | 1.000 | 0.000 | 0.000 |
| Relative-level extremes | Independent 100k | 1.000 | 1.000 | 0.000 | 0.000 |
| Unseen percussive source family | Primary | 1.000 | 0.500 | 1.000 | 0.000 |
| Unseen percussive source family | Independent 100k | 1.000 | 0.9167 | 0.000 | 0.1667 |
| Held-out overlap/width/pan | Primary | 0.099 | 0.500 | 1.000 | 0.000 |
| Held-out overlap/width/pan | Independent 100k | 0.204 | 0.500 | 0.000 | 1.000 |

The level-stratified reports show that the relative-level extreme condition was correctly separated at the validation threshold across all four held-out offsets in both runs. That is a useful narrow result: relative-level variation alone did not defeat this synthetic paired detector under the tested fixed spatial/frequency condition.

However, the detector failed catastrophically in the held-out overlap/width/pan condition: one seed set marked every single-source control as a mixture, while the independent set missed every mixture. The percussive source-family test had perfect ranking AUC in both sets, but threshold transfer still ranged from a 100% false-alarm rate to a 16.7% mixture miss rate. Thus even high ROC AUC is insufficient when the operating threshold shifts across acoustic conditions.

### Decision

The relative-level control improved the experiment and established a narrow level-robustness result, but it did not produce a reliable ambiguity detector. Do not enable automatic mixture classification, confidence gating, or abstention. Keep the score report-only and do not feed it into the movement estimator.

The next useful improvement is broader domain randomization during training—include all three procedural source families and varied spatial/frequency conditions, then test held-out combinations of those known factors on independent seeds. Keep the model and threshold selection separated from test data, and continue reporting both false alarms and missed mixtures. This is still synthetic construction discrimination, not perceptual source separation or real-recording validation.

The newer validation workflow run 13 completed successfully on commit `5cd5e9e0f3b7948197fea5908befad330ac0a45f`, including the source-seed validation correction and refreshed source-reference schema assertion. Its primary and independent reports exactly reproduced the run 9 metrics above. No production threshold or abstention policy is enabled.

Broad CI run 1981 on the same code/test state passed Linux, Windows, Android NDK, Flutter FFI, and model dataset-contract validation; macOS was skipped by the workflow. The Gold/Silver learning workflow rerun passed the full Spatial synthetic test suite and its baseline/full-range benchmark stages; the remaining movement stress stages were still running when this note was updated.


## Next challenger: domain-randomized training and selective-risk audit

The first detector learned across relative source levels but remained unstable under held-out source-family and spatial/frequency conditions. The next challenger changes the data design before changing model complexity:

- Training and validation now include harmonic, noise, and percussive source families, with seven ordered source-pair combinations.
- Every paired single/mix example matches the primary source seed and construction settings.
- Training/validation randomize primary/secondary pan, width, movement, secondary frequency offset, and relative level.
- Two source-pair compositions are withheld entirely from training and validation.
- A joint acoustic corner is excluded from training/validation while each of its marginal factor values remains represented elsewhere.
- Relative-level extremes remain a separate held-out condition.
- Test conditions are evaluated using a threshold selected on validation only, with false-alarm and missed-mixture rates reported by source pair and relative level.
- A report-only selective-risk curve checks whether examples farther from the validation threshold are actually more reliable. The score margin is not called a probability and does not activate automatic abstention.

The implementation is `synthetic/mixture_ambiguity_domain_randomization.py`. Dedicated workflow run 3 passed unit tests and both independent full experiments.

### Domain-randomized results

| Held-out condition | Seed set | ROC AUC | Balanced accuracy | Single-source false-alarm rate | Mixture miss rate |
|---|---|---:|---:|---:|---:|
| Unseen source-pair composition | Primary | 0.600 | 0.575 | 0.075 | 0.775 |
| Unseen source-pair composition | Independent 100k | 0.596 | 0.625 | 0.100 | 0.650 |
| Held-out joint acoustic corner | Primary | 0.927 | 0.850 | 0.000 | 0.300 |
| Held-out joint acoustic corner | Independent 100k | 0.816 | 0.600 | 0.750 | 0.050 |
| Extreme relative levels | Primary | 0.650 | 0.575 | 0.500 | 0.350 |
| Extreme relative levels | Independent 100k | 0.914 | 0.750 | 0.450 | 0.050 |

Validation balanced accuracy was 0.8125 and 0.8594 respectively, with false-alarm rates 0.0625 in both runs. Held-out source-pair composition is the clearest failure: the detector misses 65–77.5% of mixtures, despite a low false-alarm rate. The joint acoustic condition varies substantially across seeds. Extreme-level performance also varies and retains high false-alarm rates.

### Selective-risk interpretation

The score-margin selective-risk curve is not a dependable universal abstention signal. At 25% coverage, balanced accuracy on held-out source-pair compositions was only 0.571 and 0.650, while mixture miss rates remained 0.857 and 0.700. The highest-margin subset therefore still missed most unseen-pair mixtures. Some other conditions improved at low coverage, but the behavior did not transfer consistently across conditions or seeds.

### Decision and next gate

Domain randomization improves training diversity but does not solve composition generalization. Do not enable automatic mixture classification, confidence gating, or abstention. Do not feed the score into the movement estimator. Keep the challenger report-only.

The next experiment should include all two-source family combinations in training, then test genuinely new mixture complexity (three-source mixtures) and held-out acoustic combinations. This distinguishes pair-composition coverage from the ability to recognize more complex mixtures. Continue reporting false alarms, missed mixtures, and selective risk by condition. All results remain synthetic source-count discrimination, not perceptual source separation or real-recording validation.


## Next gate: generalize from two-source training to three-source mixtures

Because the domain-randomized challenger still missed many unseen two-source pair combinations, the next experiment includes all nine ordered two-source source-family pairs in training and validation. It then freezes the model and tests single-source controls against three-source mixtures, where source count three is absent from training.

The three held-out tests cover:
- general three-source combinations with randomized spatial/frequency/level settings;
- a joint three-source acoustic corner excluded from the two-source training distribution;
- extreme secondary/tertiary source-level combinations.

The experiment retains validation-only threshold selection, source-triplet and level-stratified error reporting, and the report-only selective-risk curve. No source count, triplet label, or renderer metadata enters the feature vector. Dedicated unit tests and two independent procedural runs are pending. This is a test of synthetic source-count generalization, not perceptual source separation.


## Three-source generalization results

Dedicated workflow run 2 passed its tests and both independent full experiments. The detector was trained only on single- and two-source scenes, with all nine ordered two-source family pairs represented. It was then frozen and evaluated on three-source scenes.

| Held-out three-source condition | Seed set | ROC AUC | Balanced accuracy | Single-source false-alarm rate | Mixture miss rate |
|---|---|---:|---:|---:|---:|
| General three-source mixtures | Primary | 0.936 | 0.863 | 0.125 | 0.150 |
| General three-source mixtures | Independent 100k | 0.949 | 0.900 | 0.075 | 0.125 |
| Joint acoustic corner | Primary | 1.000 | 0.625 | 0.750 | 0.000 |
| Joint acoustic corner | Independent 100k | 0.999 | 0.925 | 0.150 | 0.000 |
| Three-source relative-level extremes | Primary | 0.545 | 0.563 | 0.825 | 0.050 |
| Three-source relative-level extremes | Independent 100k | 0.870 | 0.863 | 0.000 | 0.275 |

The general three-source condition is encouraging: balanced accuracy reached 0.863 and 0.900, with both error types substantially lower than the earlier unseen two-source-pair experiment. This suggests the detector can generalize from two-source training to some three-source mixtures when all source-family pairs have been represented.

However, the joint acoustic corner and relative-level extremes remain seed-sensitive. In the relative-level test, one run generated an 82.5% single-source false-alarm rate, while the independent run instead missed 27.5% of mixtures. The selective-risk curve also varied: high-margin subsets helped on general three-source scenes, but the relative-level condition did not transfer consistently.

### Decision and next gate

This is the strongest evidence so far that broader source-pair training helps the detector generalize to higher source counts. It is still not a reliable all-condition ambiguity detector. Do not enable automatic mixture classification or abstention, and do not feed the score into movement estimation.

The next experiment should train across source counts one through three, with broad relative-level and acoustic randomization, then test four-source mixtures and held-out acoustic/level combinations. The purpose is to distinguish robust mixture recognition from a two-source-specific cue. Continue measuring both false alarms and misses, plus selective-risk transfer. These remain synthetic construction results, not perceptual source-count validation.


## Next gate: generalize from one-to-three sources to four

The three-source result supports the hypothesis that training across multiple source counts may improve mixture recognition. The next challenger trains on single-, two-, and three-source scenes with randomized pan, width, movement, frequency offsets, and relative levels. It then evaluates four-source mixtures that are absent from training, including general, joint-acoustic-corner, and extreme-relative-level conditions.

The implementation is `synthetic/mixture_ambiguity_four_source.py`, with a dedicated test and workflow. Threshold selection remains validation-only; test reports include source-quad and level-stratified error rates plus report-only selective-risk curves. No automatic classification or abstention is enabled. Tests and independent full runs are pending.


### Four-source generalization results

Dedicated workflow run 1 passed all unit tests and both full procedural-seed experiments. The detector was trained on single-, two-, and three-source scenes (80 paired training scenarios per seed), with randomized pan, width, movement, frequency offsets, and relative levels. It was frozen before testing four-source scenes.

| Held-out four-source condition | Seed set | ROC AUC | Balanced accuracy | Single-source false-alarm rate | Four-source miss rate |
|---|---|---:|---:|---:|---:|
| General four-source mixtures | Primary | 0.949 | 0.875 | 0.150 | 0.100 |
| General four-source mixtures | Independent 100k | 0.954 | 0.913 | 0.025 | 0.150 |
| Joint acoustic corner | Primary | 1.000 | 0.875 | 0.250 | 0.000 |
| Joint acoustic corner | Independent 100k | 0.988 | 0.700 | 0.600 | 0.000 |
| Relative-level extremes | Primary | 0.589 | 0.488 | 0.750 | 0.275 |
| Relative-level extremes | Independent 100k | 0.846 | 0.650 | 0.500 | 0.200 |

The general four-source condition is encouraging and reasonably consistent across the two seeds. The model recognizes most four-source scenes despite never seeing source count four during training. However, the relative-level stress condition remains a clear failure: one seed is near chance, and both seeds have substantial single-source false alarms. The joint acoustic corner also has high false-alarm rates despite zero missed mixtures.

The ROC AUC in the joint acoustic corner is high, but the validation-selected threshold does not transfer consistently. This illustrates why ranking quality alone is insufficient and why false alarms and misses must be evaluated at a frozen threshold. The selective-risk curve remains diagnostic only.

### Decision and next gate

The detector demonstrates useful synthetic generalization to four sources in the general condition, but it is not robust to extreme relative source levels. Do not enable automatic mixture classification, confidence-based abstention, or movement-estimator gating.

The next experiment should specifically address relative-level robustness: expand training to symmetric per-source gain offsets covering the observed stress range, while reserving more extreme gain combinations for untouched tests. Include matched single-source gain controls so the model cannot simply equate loudness or dynamic range with source count. Report calibration, false alarms, misses, and selective-risk by gain configuration. No threshold promotion without stable independent-seed results. Results remain synthetic source-count discrimination, not human-perceived source count or source separation.


## Relative-gain robustness challenger

The four-source relative-level failures motivated a targeted revision to the four-source challenger:
- Training now samples symmetric per-source relative gain offsets from -24 dB through +24 dB, rather than the earlier one-sided offset distribution.
- The single-source control retains the same primary-source gain as its paired mixture, so absolute loudness alone should not distinguish the classes.
- The held-out level stress cases extend negative relative attenuation to -48 dB, while respecting the renderer's documented source-offset bounds of [-60, +24] dB.
- The regression test explicitly renders these extreme cases and verifies the generator bounds.

The first run of the revised stress test used +30/+36 dB offsets and correctly failed the renderer's declared +24 dB upper bound. The experiment was corrected to use legal, more strongly attenuated sources instead; the renderer's safety limits were not weakened. After rerunning the affected jobs against the current branch, the four-source unit tests passed and the tiered synthetic suite passed its test stage. The revised full experiments and the broader tiered benchmark remain in progress. No revised performance result is claimed yet.


## Symmetric relative-gain experiment results

The revised four-source challenger completed both full runs after expanding training to symmetric per-source relative gains from -24 dB to +24 dB and matching each single-source control to the paired mixture's primary-source gain. The held-out four-source scenes remained unseen during training; thresholds were selected on validation only. Both run jobs, tests, and metadata-only artifact retention succeeded.

| Held-out four-source condition | Seed set | ROC AUC | Balanced accuracy | Single-source false-alarm rate | Four-source miss rate |
|---|---|---:|---:|---:|---:|
| General | Primary | 0.911 | 0.900 | 0.100 | 0.100 |
| General | Independent 100k | 0.922 | 0.825 | 0.025 | 0.325 |
| Joint acoustic corner | Primary | 1.000 | 0.625 | 0.750 | 0.000 |
| Joint acoustic corner | Independent 100k | 1.000 | 0.725 | 0.550 | 0.000 |
| Extreme relative levels | Primary | 0.609 | 0.475 | 0.675 | 0.375 |
| Extreme relative levels | Independent 100k | 0.849 | 0.625 | 0.000 | 0.750 |

The symmetric gain augmentation did not produce a robust improvement. General-condition performance remained reasonably ranked but threshold behavior differed across seeds. The acoustic-corner AUC was 1.0 in both seeds, yet false-alarm rates were 55–75%, showing severe operating-threshold transfer failure. The extreme-level condition remained unstable: the primary seed generated many false alarms and misses; the independent seed generated no false alarms but missed three quarters of the mixtures. This is not a safe detector.

### Decision

Reject promotion of this revision. Keep the detector research-only; do not enable automatic mixture classification, confidence-based abstention, or movement-estimator gating. Do not infer a reliable source-count signal from ROC AUC or general-condition accuracy alone. The gain augmentation can remain as an experiment setting, but no claim of improved relative-level robustness is supported. Further work should investigate whether the current aggregate audio features contain enough information to separate source-count effects from source recipe, spatial layout, and interference, rather than continuing to widen gain ranges or tune the threshold. All results are synthetic construction discrimination only; no human Gold, perceptual source-count validation, or real-recording evidence is present.

The corresponding experiment artifact is from the completed four-source workflow rerun; its reports contain aggregate metrics only. The paired full-range Spatial tiered benchmark also completed: standard movement-setting test R² was 0.73396, with independent seed-offset replications 0.73762 and 0.72377. The withheld movement-region test remained R² -23.3633. These scores are renderer-setting recovery, not perceptual performance.

Broad CI run 2010 on branch commit 407e3424c17cae7249406cebc0392a7cf99a2a17 passed Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation/tests, and model dataset contract validation. macOS was skipped by workflow configuration and is not counted as a pass.
