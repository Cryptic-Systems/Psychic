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
