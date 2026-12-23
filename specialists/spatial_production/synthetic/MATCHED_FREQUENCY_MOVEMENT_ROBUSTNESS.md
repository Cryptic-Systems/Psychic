# Matched frequency-resolved movement robustness factorial

## Question

The earlier matched two-source experiment found that moving one source increased high-mid and high-band temporal ILD variability when the moving source was spectrally separated by 600 Hz. This factorial tests whether that result survives harder nuisance conditions rather than treating the original recipe as representative.

## Design

Every static/moving pair shares the same scene seed, source seed, source recipe, frequency offset, relative source level, movement rate, width transform, geometry, and renderer settings. Source 0 remains stationary. Only source 1 movement (0 versus 0.18 pan extent) changes within a pair.

The factorial crosses:

- Three source recipes: harmonic+harmonic, harmonic+noise, harmonic+percussive.
- Four source-1 frequency offsets: 0, 30, 180, and 600 Hz.
- Two moving-source levels relative to source 0: 0 and -12 dB.
- Three movement rates: 0.5, 1, and 2 cycles per two-second scene.
- Two stereo-width settings: 0 and 0.5.

This yields 144 nuisance-condition cells. Four paired scenes per cell are rendered in each of two independent seed runs (1,152 pairs total). The workflow reports paired moving-minus-static changes in per-band temporal ILD standard deviation and p90-p10 range, factor-stratified summaries, and per-band valid-frame coverage. No estimator is fitted and no threshold is selected.

## Interpretation rules

- Evaluate the overall paired effect and its direction consistency, but do not let a large aggregate hide failures in overlap, low-level, recipe, movement-rate, or width strata.
- Inspect valid-frame coverage alongside effect size; a large delta with poor coverage is not robust evidence.
- A band is not assumed to identify a source. It only reports the channel-balance trajectory of energy sampled in that band.
- A positive result remains synthetic measurement evidence, not perceptual movement ground truth or real-recording validation.

## Data handling

WAVs and renderer sidecars live only in a temporary directory and are deleted after each run. Artifacts contain aggregate summaries only. Construction settings are never passed to the audio measurement function.

## Promotion gate

Do not add these measurements to the production feature contract or train a movement estimator from this experiment alone. Any candidate must survive both seed runs, maintain useful band coverage, avoid severe failures in difficult strata, and then be compared against human-reviewed listening labels and real mixture recordings. The current Spatial production model remains frozen.


## Results: primary and independent runs (2026-12-23)

The matched factorial workflow completed successfully in both seed runs (run IDs 51329710673 and 51329691954). Each report contains 144 nuisance-condition cells, 576 paired scenes, and 1,152 rendered scenes. WAVs were deleted; only aggregate summaries were retained. Neither run fitted an estimator, calibrated thresholds, or included human Gold labels.

### Aggregate paired effects

Median moving-minus-static change in temporal ILD standard deviation:

| Band | Primary median (dB) | Independent median (dB) | Positive-pair fraction, primary / independent |
|---|---:|---:|---:|
| Low | 0.0066 | 0.0060 | 91.8% / 91.3% |
| Low-mid | 0.0143 | 0.0140 | 88.4% / 89.4% |
| High-mid | 0.4593 | 0.4573 | 99.1% / 99.1% |
| High | 0.2664 | 0.2657 | 97.6% / 98.8% |

The p90-p10 range metric agrees: high-mid medians were 1.235 and 1.246 dB; high-band medians were 0.787 and 0.743 dB. Low and low-mid medians remained much smaller (0.007-0.031 dB). Median valid-frame fractions were approximately 85.5% in high-mid, 87.6% in high, and 95.2% in the two lower bands, with similar static/moving coverage.

### Hard-condition checks

- **Exact spectral overlap (0 Hz offset):** high-mid temporal-ILD standard-deviation medians were 0.220 and 0.235 dB, with 99.3% and 98.6% positive pairs. The high band was also positive in 95.8% and 97.2% of pairs. This is a smaller but persistent effect.
- **Near overlap (30 Hz):** high-mid medians were 0.232 and 0.242 dB; positive fractions were 98.6% and 99.3%.
- **Moving source -12 dB:** high-mid medians were 0.346 and 0.341 dB (98.3% positive in both runs); high-band medians were 0.148 and 0.153 dB (95.1% and 97.6% positive). The signal weakens but does not disappear in this renderer.
- **Movement rate:** all three rates retained positive high-mid effects in at least 98.4% of pairs in both runs. Effect magnitude increased at 1-2 cycles per scene compared with 0.5 cycles.
- **Stereo width:** both width settings retained positive high-mid effects in at least 98.3% of pairs and high-band effects in at least 97.2%.
- **Source recipe is a major moderator:** harmonic+noise gave the largest high/high-mid effects; harmonic+percussive was substantially smaller. Harmonic+harmonic was intermediate. This is evidence against treating one global effect size as universal.

### Decision

This is a replicated, robust synthetic measurement effect across the tested nuisance factors. It improves confidence that per-band temporal ILD variability is not merely an artifact of the original 600 Hz separation or equal source levels. However, the measurement remains an aggregate band-energy channel-balance statistic: it does not attribute movement to a source, distinguish source movement from other time-varying stereo/content changes, or establish perceptual motion. The experiment also uses only three simplified source recipes and four probes/bands; renderer realism and spectral sampling remain limitations.

**No production promotion, estimator fitting, threshold calibration, or movement claim is authorized by this result.** Next gates are broader waveform/content realism, time-varying stereo and reverberation/compression confounds, and a blind human listening pilot on rights-cleared real mixtures. The production Spatial model remains frozen.
