# Spatial multi-source ambiguity stress results

## Scope and provenance

This note records completed research-only workflows on branch `research/psychoacoustic-foundation`, commit `968e5c36fd07621127fecf30b5a4b9561ea164cd`. The runs below succeeded and retained aggregate reports. The current branch has since advanced; these are historical experiment results, not a claim that the current branch head has rerun them.

All experiments use procedural synthetic scenes, audio-only extracted features, and construction labels. Source-count and renderer metadata are excluded from model features. No human Gold recordings are present. Scores are not probabilities; thresholds are research thresholds, not production calibration. No automatic abstention is enabled.

## Held-out mixture ambiguity results

| Experiment / held-out condition | Balanced accuracy | False-alarm rate on single-source controls | Miss rate on mixtures |
|---|---:|---:|---:|
| Two-source detector / held-out overlap and width | 0.500 | 1.000 | 0.000 |
| Two-source detector / held-out source family | 0.500 | 1.000 | 0.000 |
| Two-source detector / held-out relative levels | 1.000 | 0.000 | 0.000 |
| Two-source domain-randomized detector / held-out joint acoustic corner | 0.850 | 0.000 | 0.300 |
| Two-source domain-randomized detector / held-out relative-level extremes | 0.575 | 0.500 | 0.350 |
| Two-source domain-randomized detector / held-out source-pair composition | 0.575 | 0.075 | 0.775 |
| Two-/three-source-trained detector / four-source generalization | 0.900 | 0.100 | 0.100 |
| Two-/three-source-trained detector / four-source acoustic corner | 0.625 | 0.750 | 0.000 |
| Two-/three-source-trained detector / four-source relative levels | 0.475 | 0.675 | 0.375 |
| Two-source-trained detector / three-source generalization | 0.8625 | 0.125 | 0.150 |
| Two-source-trained detector / three-source acoustic corner | 0.625 | 0.750 | 0.000 |
| Two-source-trained detector / three-source relative levels | 0.5625 | 0.825 | 0.050 |

Each listed test condition contains 80 or 96 examples, as specified by its run report. The table is intentionally not a pooled score: conditions and sample counts differ. It demonstrates strong condition dependence, not a general source-count capability.

## Selective-risk warning

The existing selective-risk diagnostic retains the highest absolute score-margin examples first. This is a useful test of whether model margins behave like reliability estimates under shift. They do not consistently do so:

- Three-source relative-level holdout: at 25% coverage, balanced accuracy is 0.50 and the single-source false-alarm rate is 1.00.
- Four-source relative-level holdout: at 25% coverage, balanced accuracy is about 0.854, but at full coverage it falls to 0.475 and false alarms rise to 0.675.
- Domain-randomized relative-level extremes: at 25% coverage, balanced accuracy is about 0.955, but at full coverage it is 0.575.

These curves are not calibrated selective guarantees. In particular, high score margin can still select confidently wrong examples. Do not use margin alone as an abstention or confidence policy.

## Interpretation

1. Synthetic source-count discrimination is sensitive to held-out source family, overlap, stereo width, source-count composition, and extreme relative levels.
2. Generalization to three or four sources in some test conditions does not transfer to other acoustic corners.
3. Static mixture geometry and width can confound movement-related features (see `MOVEMENT_GEOMETRY_WIDTH_FACTORIAL_AUDIT_RESULTS.md`).
4. A low false-alarm rate can coexist with a high mixture miss rate; report both sides rather than optimizing one.
5. The current evidence supports explicit ambiguity/insufficient-support outcomes, not forced source-count or movement claims.

## Next research direction

Test a counterfactual-stability abstention challenger before changing any model: create matched audio transformations that preserve construction truth while varying pan, width, relative levels, source overlap, and source composition; measure whether prediction instability across those views detects held-out errors better than raw score margin. Keep all transformation metadata out of feature extraction and model inputs. Evaluate with source-family and joint-condition holdouts, report coverage/error trade-offs, and reject the method if it does not improve held-out risk at matched coverage.

## Guardrails

No production feature, model, threshold, or confidence policy was changed. These synthetic results do not establish perceptual source count, source separation, localization accuracy, or transfer to real music. Real Gold human-reviewed recordings remain necessary.
