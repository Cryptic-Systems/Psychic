# Matched False-Movement Confound Audit — Results

**Status:** completed; primary and independent seed runs passed.  
**Workflow:** `Spatial Matched False Movement Confound Audit`  
**Run:** `51335809803`  
**Code commit:** `19cf9c723ae53a8cc8404f44dca7a5d82f9fb423`  
**Branch:** `research/psychoacoustic-foundation`

## Scope

This audit asked whether stationary-source effects can produce changes in frequency-resolved temporal inter-channel level difference (ILD) that resemble the change produced by actual source movement.

The factorial includes three simplified source recipes (harmonic+noise, harmonic+percussive, harmonic+harmonic), three source-frequency offsets (0, 180, 600 Hz), two relative source levels (0 and -12 dB), and six conditions (static, true movement, level modulation, frequency-dependent panning, reverberation only, and combined stationary confounds). Each run contains 72 matched pairs and 432 rendered scenes. Primary and independent seed runs were both completed.

Only aggregate reports were retained. Temporary WAVs were deleted. No estimator was fitted, no thresholds were calibrated, and no human Gold labels were used.

## Replicated results

Values below are the median paired change from the matched static condition. Positive fractions indicate the proportion of paired scenes with a positive change. The values are in dB; they are measurement effects, not perceptual scores.

### Temporal ILD standard deviation

| Condition | High-mid primary / independent | High primary / independent |
|---|---:|---:|
| True movement | +1.062 / +1.092 | +0.236 / +0.258 |
| Level modulation | +0.007 / -0.051 | +0.204 / +0.270 |
| Frequency-dependent panning | -0.003 / -0.001 | +0.526 / +0.527 |
| Reverberation only | +0.022 / +0.017 | +0.016 / +0.005 |
| Combined confounds | +0.108 / +0.088 | +0.687 / +0.762 |

### Temporal ILD p90–p10 range

| Condition | High-mid primary / independent | High primary / independent |
|---|---:|---:|
| True movement | +2.985 / +3.075 | +0.674 / +0.731 |
| Level modulation | +0.002 / -0.130 | +0.261 / +0.413 |
| Frequency-dependent panning | +0.000 / +0.002 | +1.182 / +1.215 |
| Reverberation only | +0.084 / +0.059 | +0.153 / +0.093 |
| Combined confounds | +0.220 / +0.255 | +1.241 / +1.471 |

The true-movement high-mid effects were positive in 93–99% of pairs across the two metrics and runs. Frequency-dependent panning produced a strong, independently replicated high-band response (high-band standard-deviation median about +0.53 dB; range about +1.2 dB), despite no true source movement. Combined confounds produced an even larger high-band response than the true-movement condition. Level modulation also produced a smaller but repeatable high-band change. Reverberation-only effects were comparatively small in this renderer.

In contrast, the true-movement condition produced a much larger high-mid response (standard-deviation median about +1.06 to +1.09 dB; range about +2.99 to +3.08 dB) than any individual stationary confound in this experiment. Combined confounds did raise high-mid values, but their medians remained substantially smaller.

Low and low-mid bands showed little movement-specific response in this test. These findings are specific to the current renderer, four analysis bands, and selected recipes.

## Interpretation

1. **A high-band temporal-ILD increase is not sufficient evidence of source movement.** Frequency-dependent panning alone can create a large high-band change, and the combined stationary confounds can exceed the true-movement high-band response.
2. **The high-mid band was more discriminative in this synthetic design.** True movement created a much larger and consistently positive high-mid response than the stationary confounds tested. This is a candidate diagnostic pattern, not a validated movement detector.
3. **A single scalar or band cannot establish source motion.** The observed profile depends on source spectra, overlap, level, filtering/panning, and mixture composition. A mixture-level cue cannot identify which source moved.
4. **No perceptual inference follows.** The experiment measures DSP responses on synthetic mixtures. It does not establish that a listener hears motion, that the moving source is correctly tracked, or that the same separation holds on real music.

## Engineering decision

- Do not promote high-band temporal ILD variability as a standalone movement feature.
- Keep frequency-resolved temporal ILD as a diagnostic evidence group with explicit confound warnings.
- Any future movement hypothesis should require a cross-band pattern and supporting independent evidence; it must not be converted into a hard label from these results.
- Preserve abstention when the evidence is ambiguous or when source-specific attribution is not observable.
- Do not fit a classifier, calibrate thresholds, or promote a production feature from this audit.
- Retain human listening on real, rights-cleared material as an eventual validation requirement. Its absence is a known limitation, not a reason to manufacture synthetic Gold labels.

## Reproducibility and limitations

The primary and independent runs used separate seed offsets and both completed successfully. The audit is intentionally bounded: three source recipes, two sources, three frequency offsets, two relative levels, one level-modulation setting, one frequency-panning contrast, one reverberation setting, and one movement extent. It does not cover the full diversity of real mixes, codecs, mastering, complex room responses, or listener variability.

The workflow artifact retained aggregate JSON reports only; temporary audio was deleted. The regression tests and both audit runs passed. Main CI also passed on branch head `8700bf30a518d51a55e81b4f6c55f77f5e8fdbf9` (run `51335873747`). This CI result is distinct from the audit workflow result above.
