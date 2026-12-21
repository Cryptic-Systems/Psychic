# Spatial multi-source movement stress audit

## Design and interpretation

A new frozen-estimator audit trains the existing Gold/Silver ridge baseline only on procedural single-source scenes, then applies it without refitting or model selection to four two-source counterfactual families:

1. Co-located static sources.
2. Separated static sources.
3. Separated sources with exactly one moving source.
4. Separated sources with both sources assigned the same movement extent.

The same harmonic/noise source recipes and source seeds are reused across counterfactual cases so that placement and movement changes can be compared under paired procedural content. The model receives only the existing audio-derived feature vector. Source count, source positions, source movement extents, and generator metadata are never model inputs.

The audit reports the frozen model's mixture prediction distribution. It compares predictions with synthetic construction movement only for cases where all sources share the same movement extent. For the one-mover case, the two source extents differ; a scalar mixture movement target is undefined, so the model output is deliberately not scored. This avoids silently redefining movement as a mean, maximum, or source-dominance-weighted average.

All outputs are aggregate metadata. Generated WAVs and training feature files are confined to a temporary directory and removed when the audit ends. Human Gold is absent. These are synthetic renderer-setting stress diagnostics, not perceptual movement measurements, source separation, source tracking, or real-recording validation.

## Predeclared interpretation gates

- Mixture scenes never enter training, validation, or model selection.
- A scalar construction score is emitted only when source movement extents are identical.
- A one-moving/one-static mixture has no scalar target and must remain unscored.
- No source-count or construction metadata may enter the feature vector.
- A poor result is evidence of a single-source model's domain limitation, not a reason to increase model complexity or add hidden generator labels.
- No production model, confidence threshold, or abstention policy changes from this audit alone.

## Status

Implementation and automated tests have been added to the Spatial multi-source ambiguity workflow. Results are pending CI execution. Do not treat this design note as a completed experiment or as a pass/fail result.


## First completed run: run 3

Workflow run 3 completed successfully on commit `d44ac6a8fa6839f903113a50572f20e580820b45`. The estimator was fitted on 180 single-source training scenes, with 40 validation and 40 test scenes. It was then frozen and evaluated on 12 scenes per two-source case. No mixture scene was used for fitting or model selection.

| Two-source condition | Source movement extents | Mean frozen prediction | Construction-setting MAE |
|---|---:|---:|---:|
| Co-located static | [0, 0] | 0.15490 | 0.15490 |
| Separated static | [0, 0] | 0.13149 | 0.13149 |
| Separated, one mover | [0.15, 0] | 0.11747 | Not scored: no scalar target |
| Separated, equal movers | [0.15, 0.15] | 0.12961 | 0.02039 |

The model produces substantial positive movement estimates on both static mixture cases. It also underestimates the equal-movement mixture. In the one-mover mixture the output is reported only as a diagnostic, not as an error against an invented scalar target.

The earlier broadband ILD-only probe independently found that separated static sources had mean pan-position standard deviation 0.04088, p90-p10 range 0.10687, and total variation 1.28857, while the co-located static control was zero on these metrics. The static mixture can therefore generate movement-like aggregate stereo statistics even with full temporal measurement coverage.

### Decision

The frozen single-source estimator is not a valid multi-source movement estimator. Do not promote it for mixtures, do not reinterpret the scalar output as a source track, and do not patch this by adding source-count or generator metadata to the feature vector. The evidence supports preserving a distinct mixture-ambiguity state and requiring a separate, validated multi-source target definition before any mixture model is trained.

### Independent replication

The audit now offsets both training-scene and mixture-scene seeds. Two independent seed-offset replications (100000 and 200000) have been added to the workflow. Their results are pending. The first run is a counterexample, not yet a calibrated mixture detector or an abstention threshold.
