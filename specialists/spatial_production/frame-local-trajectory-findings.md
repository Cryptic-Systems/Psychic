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
