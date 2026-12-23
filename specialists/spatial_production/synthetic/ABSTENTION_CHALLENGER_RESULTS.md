# Spatial Abstention Challenger Results

Date: 2026-12-23

Branch: `research/psychoacoustic-foundation`

## Scope

Two research-only abstention challengers were evaluated against the same frozen, domain-randomized, standardized ridge classifier. The decision threshold was selected on validation data only. Held-out evaluation used 32 paired scenarios (64 examples) from unseen percussive+percussive and noise+percussive source-pair compositions. No held-out data was used for threshold or model selection.

These are synthetic procedural source-count labels, not human perceptual ground truth. The results do not establish real-recording performance.

## Counterfactual stability

The counterfactual stability score measured the median absolute change in classifier score across matched audio transformations. It did not improve selective risk over raw confidence margin.

| Coverage | Raw-margin balanced accuracy | Stability balanced accuracy |
|---:|---:|---:|
| 25% | 62.5% | 62.5% |
| 50% | 61.4% | 51.7% |
| 75% | 63.1% | 54.7% |
| 100% | 56.3% | 56.3% |

Decision: reject stability as a promoted abstention signal under this benchmark.

## Training-support distance

Nearest-neighbour distance in training-only standardized audio-feature space was compared with raw classifier margin.

| Coverage | Raw-margin balanced accuracy | Support-distance balanced accuracy |
|---:|---:|---:|
| 25% | 62.5% | 55.5% |
| 50% | 61.4% | 54.3% |
| 75% | 63.1% | 58.6% |
| 100% | 56.3% | 56.3% |

Additional held-out metrics:
- Support-distance ROC AUC: 0.588.
- Mean support distance for correct predictions: 1.967.
- Mean support distance for incorrect predictions: 2.243.
- Overall balanced accuracy: 0.5625.
- Mixture recall: 0.34375; mixture miss rate: 0.65625.

Decision: reject the simple nearest-neighbour support-distance score as a promoted abstention signal. The small correct/incorrect distance separation is insufficient, and the selective-risk curve loses to raw margin at every partial coverage point.

## Interpretation and guardrails

- Neither challenger justifies production abstention, confidence recalibration, or changes to Spatial outputs.
- Stability under a finite set of transformations does not imply correctness.
- Nearest-neighbour distance is not a calibrated out-of-distribution probability; feature space can encode nuisance variables and source-family identity.
- Synthetic source-count labels do not establish perceptual source count.
- No human Gold recordings were used.
- Temporary WAVs were deleted; only aggregate metrics were retained.
- Production Spatial and shared platform components remain unchanged.

## Next research direction

Do not add another generic uncertainty score on top of the same feature representation. First investigate **feature identifiability and nuisance leakage at the feature-group level**:

1. Define interpretable groups for temporal movement, inter-channel level, inter-channel coherence, spectral/content, and global level.
2. On matched synthetic scenes, measure within-scene changes caused by one nuisance factor at a time and compare them with changes caused by the intended spatial factor.
3. Perform leave-one-feature-group-out and group-only diagnostic evaluations using train/validation selection only.
4. Keep source-family and geometry composition separated across splits; report per-condition errors, not only aggregate scores.
5. Reject any group whose apparent signal is dominated by static geometry, stereo width, source family, or content.
6. Only after identifiability improves should a new estimator or abstention policy be considered.

This direction addresses the observed failure mechanism rather than adding model complexity. It remains research-only and must not change production behavior without separate evidence and approval.
