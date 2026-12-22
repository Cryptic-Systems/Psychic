# Frame-local trajectory audit: corrected six-condition results

## Status and provenance

This note supersedes the earlier five-condition frame-local audit summary in
`spectral-cue-research-review.md`. The earlier report had two defects in its
interpretation: the scene-count assertion still expected five conditions after
the audit was expanded, and the audit's source-frequency offsets were not a
valid spectral-separation control for broadband noise. The corrected audit
uses six explicitly named conditions and makes no spectral-separation claim.

- Branch: `research/psychoacoustic-foundation`
- Verified commit: `070a22eeee17d6468c328730d334b217c9d4042c`
- Independent seed sets: 12 seeds per condition per set
- Conditions: 6
- Scenes: 72 per set; 144 total
- Retained output: aggregate JSON only
- Temporary WAVs and per-scene trajectories: deleted
- Model fitted: no
- Threshold selected: no

## Results

Median values from the two independent seed sets:

| Condition | Cross-band delta sign agreement A / B | Median absolute band delta (dB) A / B | Cross-band delta spread (dB) A / B | Usable transitions |
|---|---:|---:|---:|---:|
| Single moving broadband source | 1.000 / 1.000 | 0.134 / 0.135 | 0.164 / 0.162 | 279 |
| Two stationary broadband sources, opposed envelopes | 0.333 / 0.333 | 3.097 / 2.992 | 12.887 / 13.070 | 279 |
| Two stationary broadband sources, in-phase envelopes | 0.333 / 0.333 | 5.197 / 4.911 | 20.345 / 19.200 | 279 |
| Two stationary broadband sources, independent envelopes | 0.333 / 0.333 | 2.961 / 3.072 | 13.249 / 13.417 | 279 |
| One moving + one static broadband source | 0.333 / 0.333 | 2.021 / 1.845 | 9.147 / 8.558 | 279 |
| Two stationary sources, same pan | no usable transitions | — | — | 0 |

All conditions had full valid-frame coverage under the numerical support floor. That is only a software/numerical support observation, not perceptual reliability.

## Interpretation

The frame-local cross-band sign agreement statistic distinguishes the single moving broadband construction (1.0) from the tested multi-source constructions (0.333) in both seed sets. Unlike earlier scene-aggregate temporal ILD range and total variation, this local directional statistic is promising for this narrow, controlled generator family.

The result is not yet a general movement detector:

1. The generator is a simplified stereo panning renderer, not HRTF/binaural or measured-room ground truth.
2. The six conditions cover only a small set of broadband-noise recipes and pan arrangements.
3. The moving-plus-static mixture scores like the stationary mixtures. The statistic therefore does not isolate the motion of one component in a mixture.
4. The same-pan control has no usable transitions. It is a genuine non-identifiability case; absence of spatial evidence must not be interpreted as evidence of stationarity.
5. Full frame coverage says nothing about perceptual validity.
6. No threshold, error rate, calibrated confidence, or real-recording generalization has been measured.

## Decision

Keep the statistic research-only. Do not add it to the production feature schema, train a classifier, or use it to gate the current movement estimator. It is a candidate diagnostic worth adversarial testing, not a validated capability.

## Next experiment

Expand the counterfactuals without fitting a model:

- vary each stationary source's envelope depth, rate, and phase independently over wider ranges;
- vary source correlation and relative level, including dominance crossovers;
- vary pan separation and add same-pan / near-same-pan controls;
- add frequency-dependent panning to a single moving source to test cross-band sign consistency under a non-moving spatial transfer;
- add the renderer's reverberation and width settings as nuisance conditions;
- compare moving-only, moving-plus-static, and fully stationary mixtures with matched source recipes and levels;
- include held-out parameter combinations and at least two independent seed sets;
- report condition distributions and matched-pair outcomes, not only medians;
- keep no-evidence and ambiguous outcomes explicit.

Predeclare a rejection criterion before running the expanded audit: if any stationary/mixed nuisance family reproduces the moving-only sign-agreement distribution, or if the result reverses across independent seeds, do not promote the cue. Even a successful synthetic stress test would only justify further research; it would not establish perceptual or real-recording performance.

## CI verification

The following runs completed successfully on the exact verified commit:

- Main CI: run `50991838442`; Linux, Windows, Android NDK, Flutter FFI, and dataset-contract jobs passed; macOS was skipped.
- Spatial Synthetic Gold/Silver Learning: run `50991838432`; passed.
- Spatial Multi-source Ambiguity Probe: run `50991838380`; passed, including both 12-seed frame-local audit runs and metadata-only artifact upload.

This verifies code, tests, and reproducibility of the synthetic experiment only.


## Adversarial seven-family stress audit — measured outcome

A follow-up stress audit was added in commit
`dc8c22f1f14a06cd2e312f41b52a5083424425fe`. It ran seven conditions with
eight scenes per condition in each of two independent seed sets (56 scenes per
set; 112 total). Reports retain condition-level quantiles only; temporary WAVs
and per-scene measurements were not retained.

| Condition | Median sign agreement, seed set A | Median sign agreement, seed set B |
|---|---:|---:|
| Single moving reference | 1.000 | 1.000 |
| Moving source with frequency-dependent panning | 0.667 | 0.667 |
| Stationary sources, independent envelopes | 0.333 | 0.333 |
| Stationary sources, reverb and width nuisance | 0.333 | 0.333 |
| Stationary sources, near-same pan | 0.333 | 0.333 |
| Moving plus stationary source | 0.333 | 0.333 |
| Stationary sources, dominance crossover | 0.333 | 0.333 |

The stationary and mixed-source families did not reproduce the moving-reference
median in either seed set. The moving frequency-dependent-pan family had a
lower median (0.667) than the simple moving reference (1.000), showing that
the statistic is sensitive to frequency-dependent spatial transfer. This is a
meaningful limitation, not a reason to tune a threshold around this particular
renderer.

All seven families had 100% valid-frame coverage and 279 usable transitions
per scene. This is numerical support coverage only. The independent seed sets
replicated the condition-level medians; they do not establish population-level
error rates or generalization beyond the tested parameter ranges.

The audit varies envelope depth/rate/phase, relative level, pan separation,
frequency-dependent pan, stereo width, and synthetic feedback-delay
reverberation. Source waveform correlation was **not explicitly controlled**:
the generator uses deterministic independent source-index waveforms. Thus
correlation remains an untested nuisance dimension. Frequency-dependent
panning is a renderer stressor, not an HRTF or physical binaural model.

### Decision after stress test

The narrow synthetic separation survived this expanded set of stationary and
mixed-source nuisance cases, so retain the statistic as a research candidate.
Do not promote it to a general movement cue, add it to production features, fit
a classifier, select a threshold, or change the current estimator. The
frequency-dependent-pan result and uncontrolled source-correlation dimension
are concrete reasons for another measurement-focused experiment.

### Next experiment

Build matched source-waveform counterfactuals that explicitly control
inter-source correlation (identical, partially correlated, and independent
waveform pairs) while holding source recipes, levels, and pan trajectories
constant. Include moving-only, stationary-separated, and moving-plus-static
conditions. Then vary reverberation and frequency-dependent pan independently
rather than bundling nuisance settings. Report paired differences and
condition distributions over independent seeds. Preserve an explicit
no-evidence result for same-pan/near-same-pan cases. No model fitting or
threshold selection until the correlation and transfer-function sensitivity
are understood.

### CI verification for the stress audit

- Main CI run `50995846917`: passed on exact commit
  `dc8c22f1f14a06cd2e312f41b52a5083424425fe`.
- Spatial Multi-source Ambiguity Probe run `50995846895`: passed on the
  same exact commit, including all tests, both independent seven-family stress
  runs, and metadata-only artifact retention.
- Spatial Synthetic Gold/Silver Learning run `50995769854`: passed on
  commit `e7831da203afe34d67ac6d85667a162940f17ab5`; this is a separate
  workflow revision and is not represented as running on `dc8c22f`.

These runs verify software execution and synthetic experiment reproducibility,
not human perceptual truth or real-recording performance.


## Source waveform correlation counterfactual — measured outcome

Verified on commit `63d3d5c53ae664e62b602758c96c57b65e21b4ad`. The new generator controls procedural waveform-noise correlation at ρ = 0, 0.5, and 1, with matched source recipe, equal levels, fixed opposing pans, and zero-depth envelopes. The audit ran seven conditions with eight seeds each in two independent seed sets (56 scenes per set; 112 total). It retained aggregate quantiles only; temporary audio and per-scene measurements were deleted.

The key results replicated across both seed sets:

| Condition | Median cross-band sign agreement | Median absolute band delta | Median cross-band spread |
|---|---:|---:|---:|
| Single moving reference | 1.000 | 0.104 dB | 0.124 dB |
| Two stationary, independent waveforms | 0.333 | 4.91 dB | 19.02 dB |
| Two stationary, partially correlated waveforms (ρ=0.5) | 0.333 | 3.15 dB | 13.15 dB |
| Two stationary, identical waveforms (ρ=1) | no usable transitions | — | — |
| Moving + stationary, independent | 0.333 | 4.44 dB | 18.05 dB |
| Moving + stationary, partially correlated (ρ=0.5) | 0.333 | 2.97 dB | 12.56 dB |
| Moving + stationary, identical (ρ=1) | 1.000 | 0.044 dB | 0.054 dB |

The identical stationary pair produced no measurable transitions, so it is a no-evidence case, not evidence that the sources are stationary. More importantly, the identical-waveform moving-plus-static mixture reproduced the moving-reference sign-agreement statistic (1.0), but with a very small absolute band change. This demonstrates that sign agreement alone is insufficient: a nearly zero-amplitude change can have perfectly consistent signs. Any future cue must jointly represent directional consistency, change magnitude, and evidence support, and must abstain when the signal is degenerate.

Partial correlation reduced the stationary mixture's median absolute band change and cross-band spread relative to independent sources, while sign agreement remained at 0.333. The effect is reproducible in the two seed sets, but this is a narrow procedural-noise construction and not a model of real correlated recordings. It does not validate a movement detector or a perceptual threshold.

### Decision and next experiment

Keep the statistic research-only; do not add a feature, classifier, threshold, or production gate. The next controlled test should separate waveform correlation from source dominance and motion: sweep relative level independently of ρ, include nonzero and asymmetric envelopes, and add small pan/motion amplitudes around the numerical evidence floor. Include near-identical but not identical waveforms (e.g. ρ values close to 1), independent seeds, and a deliberate zero-change/no-evidence control. Report sign agreement together with absolute change and support count. Predeclare that a high sign-agreement score with near-zero change must be classified as insufficient evidence, never as movement.

### CI verification

- Spatial Multi-source Ambiguity Probe run `50999135912`: passed on exact commit `63d3d5c53ae664e62b602758c96c57b65e21b4ad`; all 22 job steps completed, including generator tests, correlation audit tests, two independent correlation runs, and metadata-only artifact upload.
- Main CI run `50999135878`: passed on the same exact commit; Flutter FFI, Windows, Android NDK, Linux, and dataset-contract jobs passed; macOS was skipped.
- The other seven spatial workflows triggered by the generator change also passed on the same exact commit.

This verifies implementation and synthetic reproducibility only. It does not establish perceptual truth, real-recording validity, or production readiness.
