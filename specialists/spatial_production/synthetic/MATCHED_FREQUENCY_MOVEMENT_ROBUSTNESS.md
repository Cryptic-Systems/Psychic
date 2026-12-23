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
