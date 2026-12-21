# Frequency-resolved Spatial ILD diagnostic evidence

## Purpose and design

The broadband ILD movement probe produced false movement indications on stationary mixtures. The four-source ambiguity classifier also failed stable threshold transfer across independent seeds. Rather than fit another classifier, this experiment asks whether coarse frequency-resolved channel balance exposes a useful physical distinction that broadband aggregation hides.

The offline probe computes four coarse Goertzel bands from stereo PCM16 windows (low, low-mid, high-mid, high). Each band has an independent relative-energy validity gate. It reports per-band ILD summaries, between-band mean ILD spread, and within-frame cross-band spread. It does not infer source count, source tracks, perceptual position, or confidence.

Five controlled synthetic cases are compared:
- co-located stationary two-source mixture;
- separated stationary two-source mixture;
- separated two-source mixture with both sources moving;
- one moving source;
- one stationary source with deliberately frequency-dependent panning.

Each condition includes harmonic/noise, harmonic/percussive, and noise/percussive source recipes. The experiment uses 12 scenes per case and two independent procedural seed offsets. No estimator is fitted; no threshold is calibrated; audio is temporary and only aggregate reports are retained.

Implementation:
- `synthetic/frequency_resolved_spatial_ild.py`
- `synthetic/test_frequency_resolved_spatial_ild.py`
- `.github/workflows/spatial-frequency-resolved-ild.yml`

## Results

Median across scenes, primary seed and independent seed respectively:

| Condition | Between-band mean ILD spread (dB) | Within-frame cross-band spread (dB) | Frames with at least 2 valid bands |
|---|---:|---:|---:|
| Co-located static pair | 0.00 / 0.00 | 0.00 / 0.00 | 0.941 / 0.944 |
| Separated static pair | 3.05 / 3.11 | 0.150 / 0.156 | 0.946 / 0.941 |
| Separated equal movers | 1.85 / 1.68 | 0.097 / 0.080 | 0.941 / 0.941 |
| Single moving source | 0.066 / 0.060 | 0.0137 / 0.0151 | 0.952 / 0.952 |
| Single frequency-panned source | 14.96 / 14.85 | 14.96 / 14.85 | 0.952 / 0.952 |

The broad patterns replicate across the independent seed:
- Co-located static sources remain the zero-spread control.
- Separated static mixtures show greater between-band mean ILD spread than the single moving source, but their within-frame cross-band spread remains small.
- The single frequency-panned source produces much larger cross-band spread than every other case. Thus a single source with frequency-dependent spatial response can strongly mimic or exceed the proposed mixture cue.
- The equal-moving mixture lies between separated static mixtures and the single moving source on the reported band-spread summaries.

The 10th–90th percentile range for separated static between-band spread was wide (about 2.3–13.3 dB in the primary seed and 2.5–13.3 dB in the independent seed), showing substantial scene dependence. The single frequency-panned control was consistently around 14.5–16.4 dB.

## Interpretation and decision

Frequency-resolved ILD contains additional structure not visible in the single broadband trajectory, and the main patterns replicated across two seed offsets. However, the strongest band-disagreement cue is also produced by a single source with frequency-dependent panning. It is therefore not a reliable source-count indicator. The between-band means also vary substantially across mixtures and source recipes.

Decision:
1. Keep this measurement research-only; do not add it to the production feature schema or the mixture detector.
2. Do not use band spread as confidence, source count, movement, or abstention evidence.
3. The result supports preserving frequency-dependent spatial behavior as a separate measurement dimension rather than collapsing it into one broadband pan number.
4. Next, if this line is continued, compare matched per-source frequency responses and matched spectral overlap conditions. The experiment must determine whether any feature distinguishes mixtures from a single frequency-panned source across independent source recipes before model fitting is considered.
5. Continue to treat source separation, perceptual spatial localization, and real-recording generalization as unvalidated. Human Gold is absent.

## Verification

- Frequency-resolved ILD workflow run 2 (50823701376): tests, primary experiment, independent-seed experiment, aggregate reporting, and metadata-only artifact retention succeeded.
- The workflow artifact contains only two aggregate JSON reports. No WAVs or per-scene measurements were retained.
- Broad CI for the latest implementation commit is being checked separately; do not infer cross-platform success from the dedicated diagnostic workflow alone.


## Matched spectral-overlap counterfactual extension

The initial frequency-band probe showed that a single frequency-panned source can produce large cross-band ILD disagreement. The follow-up therefore paired the spectral-overlap family on identical scene/source seeds and harmonic source recipes, changing only the second source's frequency offset. Mixture cases use two harmonic sources; the single-source control uses one harmonic source with frequency-dependent pan offsets matched to the mixture pan offsets. The source-frequency offsets are 0, 30, 180, and 600 Hz. The diagnostic remains measurement-only: no model fitted, no thresholds selected, no source-count prediction.

| Synthetic condition | Between-band mean ILD spread, primary / independent (dB) | Within-frame cross-band spread, primary / independent (dB) |
|---|---:|---:|
| Exact-frequency overlap | 0.283 / 0.190 | 3.000 / 2.875 |
| Near overlap (30 Hz) | 6.877 / 7.020 | 7.579 / 7.521 |
| Partial harmonic overlap (180 Hz) | 13.441 / 13.448 | 13.436 / 13.445 |
| Spectrally separated (600 Hz) | 13.452 / 13.450 | 13.496 / 13.498 |
| Single frequency-panned matched control | 7.646 / 7.692 | 7.648 / 7.693 |

The controlled spectral offset has a repeatable effect: exact overlap produces little between-band mean ILD spread, near overlap produces an intermediate value, and partial/separated cases produce large values. The single frequency-panned control closely matches the near-overlap mixture on these summaries. Therefore bandwise disagreement depends on spectral overlap and can be reproduced by one source with frequency-dependent panning. It is not a source-count cue. The result also shows that one broadband pan or one band-spread scalar cannot preserve the relevant ambiguity.

Decision: retain the diagnostic as research-only evidence; do not add these metrics to production features, source-count logic, confidence, or abstention. Future work should model frequency-dependent spatial response and spectral overlap as separate explanatory factors and test more varied source recipes and crossover responses before any estimator is fitted. Synthetic renderer settings remain construction truth only; human Gold and real-recording validation remain absent.

Workflow run 7 (50826453600) completed successfully on commit 0a87b58a5e3d2f4faf0671518964816241ba23f5. Unit tests, primary run, independent seed run, aggregate reports, and metadata-only artifact retention all passed. The artifact retained two aggregate JSON reports only; generated WAVs were temporary and deleted.
