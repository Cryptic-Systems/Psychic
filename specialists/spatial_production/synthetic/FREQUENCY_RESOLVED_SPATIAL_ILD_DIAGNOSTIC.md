# Frequency-resolved Spatial ILD diagnostic

## Purpose

This offline experiment checks whether coarse frequency-band interchannel level differences (ILD) provide useful evidence about which spectral regions contribute to changing stereo position. It is a diagnostic only: no model is fitted, no thresholds are calibrated, and no production feature schema is changed.

The measurement uses four Goertzel-bin groups over short Hann-windowed frames. At the diagnostic sample rate of 12 kHz, the sampled bin centres are 46.875, 93.75, 140.625, 187.5, 281.25, 375, 562.5, 750, 1125, 1500, 2250, and 3000 Hz. These are sparse spectral probes, not continuous full-band filters.

## Earlier diagnostic findings

The original 10-case experiment was repeated with two independent seed offsets (12 scenes per case in each run). The aggregate report showed:

- A single frequency-panned source produced large mean between-band ILD spread (about 14.9 dB).
- A single moving source with no frequency-dependent panning produced near-zero between-band spread (about 0.06 dB).
- A static pair separated in pan produced a smaller but nonzero between-band spread (about 2.8–3.8 dB).
- Harmonic source overlap strongly changed between-band spread: exact frequency overlap was about 0.2–0.3 dB, near overlap about 6.9–7.0 dB, and partial/spectrally separated cases about 13.4–13.5 dB.
- The matched single-source frequency-panned control still produced about 7.6–7.7 dB spread, versus about 14.9 dB for the stronger frequency-panned case.

These results show that cross-band ILD spread responds to frequency-dependent panning and mixture spectral overlap. It is not a movement detector. A large cross-band difference can arise from static spectral/position structure.

## Matched one-source-moves extension

The diagnostic now includes a matched two-source static/moving pair. For each scene index, both cases use the same scene seed, source seed, source recipe, source frequency offsets, source levels, source pans, and renderer settings. Source 0 remains stationary; source 1 moves by 0.18 pan units only in the moving condition. The only intervention difference is source 1 movement.

The probe now reports temporal ILD standard deviation and p90–p10 range within each frequency band, plus paired moving-minus-static deltas. This avoids confusing between-band spread with within-band temporal movement.

### Replicated results

The workflow completed successfully on commit `58b2ec3e4cb35c5120a0c8efe82dd89d6638a862`. Diagnostic tests passed, the primary run and independent seed run both completed, and the workflow retained aggregate-only reports. Each matched comparison contains 12 paired scenes.

Median paired change in within-band temporal ILD standard deviation (moving minus static):

| Band | Primary run (dB) | Independent run (dB) |
|---|---:|---:|
| Low | +0.0118 | +0.0080 |
| Low-mid | +0.0078 | +0.0069 |
| High-mid | +0.6555 | +0.5715 |
| High | +0.2151 | +0.2388 |

The 10th-percentile paired deltas were positive in both runs for high-mid (primary +0.3019 dB; independent +0.3225 dB) and high (primary +0.0208 dB; independent +0.0168 dB). Low and low-mid effects were much smaller and near zero.

The per-band scene summaries are consistent with the paired result: in the moving condition, high and high-mid temporal ILD standard deviations rose to roughly 2.17 dB in both runs, while low and low-mid remained close to their static-control levels.

## Interpretation

This is promising synthetic evidence that band-specific temporal ILD can preserve a moving source's contribution when its spectral energy is concentrated more strongly in particular bands, while the lower bands remain dominated by the stationary source.

It does **not** establish general source attribution. The effect is partly a consequence of the controlled harmonic recipe and the chosen 600 Hz source-frequency offset. Real sources have overlapping harmonics, changing spectra, reverberation, compression, masking, stereo effects, and mastering. Sparse Goertzel probes can also miss energy between the selected bins. The observed bandwise movement effect may weaken or disappear when sources overlap spectrally or share similar content.

## Decision and next gate

- Keep these measurements research-only; do not add them to the production Spatial feature schema yet.
- Do not infer source identity or source separation from bandwise ILD.
- Extend the matched experiment across stronger spectral overlap, noise/percussive/harmonic source combinations, relative-level imbalance, width, static geometry, and movement rates.
- Compare bandwise temporal ILD against the existing broadband features on identical scenes, and report per-band valid-frame coverage and abstention.
- Only after robustness across those nuisance conditions should a compact bandwise feature set be considered for a human-labelled listening benchmark.

Audio files are temporary and deleted. Reports contain aggregate statistics only. Synthetic construction settings are not perceptual labels, and no human Gold labels are present.
