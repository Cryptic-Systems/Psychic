# Spatial feature-scale identifiability audit — results

**Status:** completed synthetic diagnostic; findings are not production acceptance criteria  
**Branch:** `research/psychoacoustic-foundation`  
**Audit commit:** `beca598066828583c0376b79f998e6f877c0801b`  
**Workflow:** Spatial Synthetic Gold Silver Learning, run `51276563777`  
**Artifact:** `psychic-spatial-feature-scale-audit-200`  
**Feature schema:** `0.6.0`

## Execution integrity

- Three matched experiment families: movement, source geometry, and stereo width.
- 30 independent base seeds per family; 270 rendered scenes total.
- 30 valid pairs for the measurements summarized below; no excluded pairs for these measurements.
- Rendered WAVs and per-scene feature vectors were not retained.
- Renderer settings were not passed to the audio feature extractor.
- No model was fitted, no thresholds were selected, and no production feature was changed.
- Construction truth is synthetic renderer configuration only, not perceptual ground truth.

## Results

Values below are paired median signed deltas in each feature's native unit. The reported baseline MAD is calculated from baseline scenes only. A zero MAD means a normalized ratio is intentionally unavailable; it does not mean the feature is insensitive.

### Movement extent

| Feature | Extent 0.2 delta | Extent 0.5 delta | Baseline MAD | Interpretation |
|---|---:|---:|---:|---|
| ILD range | +5.540 dB | +15.278 dB | 0 | Strong response to the constructed motion |
| ILD standard deviation | +1.956 dB | +5.257 dB | 0 | Strong response to the constructed motion |
| ILD linear slope | +3.577 dB/s | +9.526 dB/s | 0 | Responds monotonically to this motion recipe |
| Pan total variation | +0.368 | +0.920 | 0 | Responds to movement in this single-source recipe |
| Pan-position standard deviation | +0.0708 | +0.1770 | 0 | Responds to movement in this single-source recipe |
| Mid/side energy ratio | +206.020 dB | +214.142 dB | 0.001461 | Numerically dominated by a near-degenerate baseline; do not interpret as a useful effect-size ranking |

The movement treatment also changes content crest factor (+1.110 dB and +2.246 dB). Other listed content descriptors move much less in this recipe. This is a warning that time-varying panning can alter measurements presented as content-only descriptors; those descriptors are not automatically spatial-transform invariant.

The pan autocorrelation features were unsupported for this one-source recipe (zero valid pairs) and must remain unavailable, not imputed.

### Static source geometry / inter-source pan separation

| Feature | Separation 0.6 delta | Separation 1.2 delta | Baseline MAD |
|---|---:|---:|---:|
| ILD mean | +1.738 dB | +4.268 dB | 0.01285 dB |
| Mid/side energy ratio | +9.687 dB | +16.224 dB | 0.03126 dB |
| Interchannel correlation | -0.06277 | -0.30963 | 0.000101 |
| Pan total variation | +0.4208 | +1.0629 | 0.005938 |
| Pan-position standard deviation | +0.01799 | +0.04532 | 0.000110 |
| Pan-position p90–p10 range | +0.04676 | +0.11874 | 0.000455 |

**Important confound:** the sources are static in this family, yet pan-trajectory summary features change substantially as their fixed separation changes. These features therefore cannot be treated as unambiguous evidence of source movement in mixtures. A single-source movement result does not establish movement identifiability in multi-source material.

Some content descriptors also shift with geometry, especially zero-crossing rate (+0.0202 and +0.0739) and spectral centroid (+0.0339 Hz and +0.1407 Hz). Their response is smaller than the primary stereo/ILD changes in native units, but reinforces the need to test feature invariance rather than assume it.

### Stereo width with fixed source positions

| Feature | Width 0.4 delta | Width 0.8 delta | Baseline MAD |
|---|---:|---:|---:|
| Mid/side energy ratio | +4.441 dB | +8.188 dB | 0.03122 dB |
| ILD mean | +2.305 dB | +4.315 dB | 0.03361 dB |
| Interchannel correlation | -0.04441 | -0.20058 | 0.000646 |
| Pan total variation | -0.03961 | -0.05869 | 0.01399 |
| Pan autocorrelation peak | -0.01711 | -0.03567 | 0.004293 |
| Content crest factor | +1.273 dB | +2.187 dB | 0.09987 dB |
| Content spectral centroid | -0.0788 Hz | +1.7583 Hz | 7.2681 Hz |

The width transform changes the expected stereo descriptors, but it also changes pan-trajectory summaries despite unchanged source trajectories. It changes content crest factor materially and spectral centroid at the stronger setting. Consequently, neither movement proxies nor content descriptors can be assumed invariant under width processing.

## What this establishes — and what it does not

1. The current feature extractor is sensitive to the three tested synthetic transformations.
2. Sensitivity is not the same as identifiability. In particular, static multi-source geometry changes movement-summary features, and stereo width changes movement-summary features without moving sources.
3. Near-zero baseline MAD makes normalized ratios unstable or undefined. Huge ratios are not evidence of perceptual salience; native-unit deltas and paired distributions must remain visible.
4. These results cover one simplified recipe per family, equal-power panning/stereo widening, one sample rate and duration, and no HRTF or measured room. They do not establish transfer to real music, perceptual localization, source separation, or model generalization.
5. The audit is a diagnostic only. No feature should be promoted, weighted, calibrated, or thresholded from these results.

## Next experiment: disentangle movement from static mixture geometry

Prioritize a matched factorial counterfactual rather than fitting a new movement regressor:

- Keep source count, source waveforms, levels, and stereo transform fixed.
- Compare one static source, multiple static sources at increasing pan separations, and genuinely moving sources.
- Include reciprocal trajectories and more than one independent source recipe.
- Cross static geometry with movement so that the same trajectory is observed under different static mixture layouts.
- Separately apply stereo-width transforms to the exact same rendered mixture and test whether movement summaries remain invariant.
- Report frame-local and track-level cues separately, including abstention/validity coverage.
- Retain only aggregate paired results; do not feed construction settings or source references to the extractor.

**Decision gate:** until movement features distinguish genuine motion from static multi-source geometry and width-induced changes across independent recipes, keep them diagnostic/ambiguous for mixtures. Do not change the production estimator on this synthetic audit alone.
