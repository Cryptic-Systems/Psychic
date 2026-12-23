# Spatial movement/geometry/width factorial audit results

## Scope

- Commit under test: `554b9b92a64142b61b180170eff73f9acb4a0224`
- Workflow: Spatial Synthetic Gold/Silver Learning, run `51292020450` (success).
- Factorial artifact: `psychic-spatial-factorial-audit-204`.
- 20 independent seeds; 13 conditions per seed; 260 rendered scenes; 21 audio-only features.
- The extractor received audio paths only. Renderer settings were not passed to extraction.
- Aggregate paired deltas only were retained; no audio or per-scene features were retained.
- No model fit, thresholds, or production feature changes in the factorial audit.
- Truth is synthetic renderer construction only, not perceptual ground truth.

## Key paired results

All values below are median paired deltas in native feature units. Each comparison has 20 valid seed pairs. They are descriptive synthetic sensitivities, not perceptual salience.

### Actual movement, fixed geometry and width

At medium source separation (0.6), comparing one moving source (extent 0.2) against both sources static:

| Feature | Median delta |
|---|---:|
| ILD range | +4.1728 dB |
| ILD standard deviation | +1.0213 dB |
| ILD linear slope | +2.8962 dB/s |
| Pan position standard deviation | +0.0345 |
| Pan p90–p10 range | +0.0864 |
| Pan total variation | +0.0546 |
| Pan autocorrelation peak | -0.2680 |

Movement sensitivity is present in this controlled recipe, but its magnitude depends on static source geometry. For example, one-moving-source ILD range deltas are +4.4133 dB, +4.1728 dB, and +3.8438 dB at separations 0.2, 0.6, and 1.2 respectively. The corresponding pan-position standard-deviation deltas are +0.0499, +0.0345, and +0.0146.

### Static geometry changes with no source movement

Comparing static separation 0.6 and 1.2 against static separation 0.2:

| Feature | Separation 0.6 | Separation 1.2 |
|---|---:|---:|
| ILD range | +1.5431 dB | +4.4997 dB |
| Pan position standard deviation | +0.0179 | +0.0455 |
| Pan total variation | +0.4205 | +1.0627 |
| Interchannel correlation | -0.0630 | -0.3107 |
| ILD linear slope | +0.0014 dB/s | +0.0036 dB/s |

This is the clearest identifiability warning: static separation substantially changes several movement-summary features even though both source trajectories remain static. In this recipe, pan total variation's static-geometry response is much larger than its one-moving-source response at medium separation (+1.0627 versus +0.0546). It must not be interpreted as an unambiguous movement measure in a mixture.

### Stereo width changes with fixed source trajectories

For static sources, comparing width 0.8 against width 0.0:

| Feature | Median delta |
|---|---:|
| ILD range | +0.6850 dB |
| ILD standard deviation | +0.2088 dB |
| Pan position standard deviation | -0.0008 |
| Pan total variation | -0.0129 |
| Pan autocorrelation peak | -0.0182 |
| Interchannel correlation | -0.2257 |
| Mid/side energy ratio | +7.3718 dB |

Width has a large effect on channel-relationship features, while its effect on these pan-trajectory summaries is smaller than the static-geometry confound in this particular renderer. This does not establish invariance to other width processors.

## Model evidence: do not promote a condition-aware regressor

The existing mixed-condition holdout report compared an audio-only global ridge model with an audio-feature interaction ridge model. On the 100-example test split:

| Model | MAE | RMSE | R² |
|---|---:|---:|---:|
| Global audio-feature ridge | 0.035996 | 0.046982 | -8.5621 |
| Condition-aware interaction ridge | 0.042092 | 0.053209 | -11.2646 |

The interaction model performed worse. The condition-aware experiment explicitly did not feed generator settings or condition metadata to the model. These negative R² values confirm that the present synthetic movement target remains poorly identified on this mixed-condition holdout; adding interactions did not solve it.

One-factor nuisance ablations also remain weak for movement extent (test R² approximately -3.71 for placement-pan ablation, -4.51 for stereo-width ablation, and -4.40 for source-kind ablation). These are synthetic-only diagnostics and should not be treated as estimates of real-recording performance.

## Decision

1. Do not promote pan total variation, pan-position spread, ILD range, or any other current feature as a standalone movement estimator from these results.
2. Do not increase model complexity or change production weights based on this synthetic evidence.
3. Treat movement evidence in mixtures as potentially confounded by static source geometry and stereo processing. Prefer explicit uncertainty/abstention when evidence is ambiguous rather than forcing a movement estimate.
4. The next useful research step is a new, independently varied multi-recipe counterfactual audit: vary source count, source spectra, overlap, pan trajectories, and width processing across recipe families, with matched static controls and family-held-out evaluation. Keep renderer settings out of extraction and model inputs.
5. Real Gold human-reviewed recordings are still required before claiming perceptual validity or production readiness.

## Limitations

One harmonic-plus-noise recipe, simplified panning and width processing, no HRTF or measured rooms, and no human perceptual labels. The paired effects describe this synthetic renderer only. They do not establish causal independence in real mixtures, localization accuracy, source separation, or transfer to commercial music.
