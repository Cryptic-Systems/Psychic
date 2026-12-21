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

## Completed initial run

Workflow run 3 completed successfully on commit `d44ac6a8fa6839f903113a50572f20e580820b45`. The estimator was fitted on 180 single-source training scenes, with 40 validation and 40 test scenes. It was then frozen and evaluated on 12 scenes per two-source case. No mixture scene was used for fitting or model selection.

| Two-source condition | Source movement extents | Mean frozen prediction | Construction-setting MAE |
|---|---:|---:|---:|
| Co-located static | [0, 0] | 0.15490 | 0.15490 |
| Separated static | [0, 0] | 0.13149 | 0.13149 |
| Separated, one mover | [0.15, 0] | 0.11747 | Not scored: no scalar target |
| Separated, equal movers | [0.15, 0.15] | 0.12961 | 0.02039 |

The model produces substantial positive movement estimates on both static mixture cases. It also underestimates the equal-movement mixture. In the one-mover mixture the output is reported only as a diagnostic, not as an error against an invented scalar target.

The earlier broadband ILD-only probe independently found that separated static sources had mean pan-position standard deviation 0.04088, p90-p10 range 0.10687, and total variation 1.28857, while the co-located static control was zero on these metrics. The static mixture can therefore generate movement-like aggregate stereo statistics even with full temporal measurement coverage.

## Independent replication: workflow run 6

Workflow run 6 completed successfully on commit `a6301b1b83875007c6d7d83597f0d597a56e7845`. It repeated the frozen-estimator evaluation on two additional independent procedural seed offsets (100000 and 200000), as well as the original seed set. Each case contains 12 mixture scenes. Mixture scenes were not used for fitting or model selection, and source-count/construction metadata were not features.

| Two-source condition | Seed 0 mean prediction | Seed 100000 | Seed 200000 |
|---|---:|---:|---:|
| Co-located static | 0.15490 | 0.13407 | 0.01549 |
| Separated static | 0.13149 | 0.13122 | 0.12436 |
| Separated, one mover | 0.11747 | 0.11591 | 0.11208 |
| Separated, equal movers (0.15 each) | 0.12961 | 0.12804 | 0.12678 |

Construction-setting MAE for the two semantically unambiguous static conditions equals the positive mean prediction. For equal movers, MAE was 0.02039, 0.02196, and 0.02322 respectively. The one-mover case remains unscored because its sources have different movement extents and there is no defined scalar mixture target.

The separated-static false positive is consistent across all three seed sets (mean prediction 0.12436–0.13149). The co-located-static prediction varies substantially, so the failure is condition-dependent rather than universal. Equal-moving scenes are consistently underestimated in this narrow synthetic setup. These are frozen-model construction-setting diagnostics only; they do not establish perceptual accuracy or real-recording behavior.

### Decision

The frozen single-source estimator is not a valid multi-source movement estimator. Do not promote it for mixtures, do not reinterpret the scalar output as a source track, and do not patch this by adding source-count or generator metadata to the feature vector. Preserve a distinct mixture-ambiguity state and require a separately defined, validated multi-source target before any mixture model is trained.

The replication is evidence of a repeatable failure mode for separated stationary harmonic/noise mixtures, not a calibrated mixture detector or an abstention threshold. Next, test whether an audio-only ambiguity diagnostic can separate single-source from mixture conditions across broader source families, relative levels, overlap, and placement, while explicitly measuring false-abstention cost. Keep any candidate diagnostic report-only until independent validation supports thresholds.

## CI status

The dedicated multi-source ambiguity workflow run 6 passed all steps, including tests, baseline evaluation, both independent seed replications, aggregate diagnostics, and metadata-only artifact retention. The broad CI run 1955 on the same commit was cancelled; no fresh full-CI pass is claimed.
