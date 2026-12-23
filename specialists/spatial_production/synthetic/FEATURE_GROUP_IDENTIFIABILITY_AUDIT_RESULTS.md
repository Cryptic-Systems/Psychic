# Spatial Feature-Group Identifiability Audit Results

**Run:** GitHub Actions run 51309246751  
**Commit:** 8f0965febb30d61a03cea9d7bc0acd58fc8dbe26  
**Artifact:** `psychic-spatial-feature-groups-222`  
**Status:** Spatial Synthetic workflow passed; Main CI passed on the same commit.

## Scope and controls

The audit rendered 120 temporary scenes: five one-factor interventions, 12 matched seeds per intervention, and paired before/after renders. The extractor received rendered audio paths only. Renderer settings were not passed to extraction. WAVs were temporary and deleted; the report retained aggregate paired feature deltas only.

Interventions were intended source movement, static source geometry, stereo width, source content, and global level. These are synthetic construction interventions, not perceptual ground truth. No model was fitted and no production feature was changed.

## Findings

The most important result is that movement-related measurements are not uniformly movement-specific.

| Feature | Intended movement | Static geometry | Stereo width |
|---|---:|---:|---:|
| ILD standard deviation (dB) | 5.258 | 1.353 | 0.058 |
| ILD range (dB) | 15.278 | 3.937 | 0.337 |
| ILD mean absolute step (dB) | 0.980 | 1.083 | 0.050 |
| ILD linear slope (dB/s) | 9.527 | 0.069 | 0.047 |
| Pan-position standard deviation | 0.177 | 0.041 | 0.003 |
| Pan p90–p10 range | 0.460 | 0.107 | 0.007 |
| Pan total variation | 0.920 | 0.958 | 0.064 |
| Pan directional consistency | 0.085 | 0.004 | 0.012 |
| Pan direction reversals | 2 | 0 | 0 |

Values are median absolute paired deltas in each feature's native units. Comparisons are meaningful down a feature column (same feature across interventions), not across rows with different units.

### Interpretation

- **Promising movement candidates:** ILD slope, pan-position spread/range, and direction reversals were much more responsive to intended movement than to the tested static-geometry and width interventions.
- **Not movement-specific:** pan total variation changed slightly more under static geometry than under intended movement (0.958 versus 0.920). ILD mean absolute step was also at least as sensitive to the tested static-geometry intervention (1.083 versus 0.980). These should not be treated as standalone motion evidence.
- **Condition-sensitive:** ILD standard deviation and range respond to movement, but static geometry also produces material changes.
- **Stereo descriptors are not isolated:** movement, static geometry, and width all changed mid/side and/or interchannel correlation measurements. This is expected for rendered mixtures, but rules out naïve one-feature interpretations.
- **Global-level anomaly:** the mid/side energy ratio changed by about 15 dB under a level-only intervention, while most other features remained effectively unchanged. Since an ideal linear ratio should be invariant to common gain, this may reflect quantization, numerical floors, or the particular near-mono recipe. It requires a targeted level-invariance test before the feature is trusted.
- **Schema gap:** no dedicated calibrated absolute loudness feature exists. The current RMS envelope coefficient of variation is not an absolute loudness measure.

The audit's cross-feature group medians are retained for diagnostics only. They combine heterogeneous native units and must not be interpreted as comparable salience scores or used to rank groups.

## Decision

Do not promote a global movement score, pan total variation, ILD range, or the group medians as reliable movement evidence from this experiment. The evidence supports a narrower hypothesis: slope, directional structure, and robust pan spread may be more selective in these recipes, but transfer is unproven.

## Next experiment

Build a targeted invariance/identifiability audit around the candidate movement descriptors:

1. Hold the moving trajectory fixed while varying static source placement, source count, source family, stereo width, relative level, and channel gain balance.
2. Include static controls with identical geometry but no motion, and reverse/periodic trajectories with matched movement extent.
3. Test global gain over a wider range and explicitly check whether mid/side ratios remain invariant above quantization floors.
4. Report per-feature paired effects and nuisance-to-motion ratios only where denominator stability and matched-pair validity permit; never pool unlike units.
5. Keep all rendering settings out of extraction, retain aggregate results only, and fit no production model until the candidate features survive these tests.

No production changes are authorized or justified by this audit.


## Subsequent audit qualification — intervention recipes are not cross-matched

A deeper repository audit identified an important limitation in the comparisons above. The intended-movement pair uses one harmonic source, while the static-geometry and stereo-width pairs use two sources (harmonic plus noise). Each intervention's before/after scenes share seeds and source seeds, so the within-intervention paired deltas are valid descriptions of those particular changes. However, the intervention arms do not share a common base scene or source recipe.

Therefore, cross-intervention comparisons such as pan total variation 0.920 under intended movement versus 0.958 under static geometry are **not a controlled movement-versus-geometry selectivity estimate**. They are a warning that both recipes can produce large changes in the same feature, but source count and source content differ between the arms. The earlier wording that directly compared their magnitudes should not be used as a quantitative conclusion.

A proper selectivity estimate requires a common-base factorial: same source count, source waveforms, source family, levels, seeds, and baseline geometry, with movement and nuisance factors varied independently and in matched combinations. The earlier movement/geometry/width factorial audit is closer to this design and should be treated as stronger evidence for geometry confounding.

This qualification does not remove the core conclusion that the current aggregate ILD/pan features are not source-specific and are vulnerable to mixture geometry. It narrows what can be inferred from this particular five-intervention audit.


## Follow-up measurement correction — M/S gain invariance

The stereo measurement implementation was corrected after the global-level anomaly above.

- The M/S side-to-mid ratio now uses a floor relative to mid-channel energy rather than independent absolute floors on numerator and denominator.
- Near-zero mid energy is explicitly marked as an upper-censored measurement; silence is marked as insufficient signal energy and returns no numeric width value.
- The result includes a width-proxy status and the relative floor used.
- Regression tests cover common-gain invariance for exact mono and near-mono signals, silence observability, and existing stereo measurement behavior.

This is a measurement-integrity correction, not evidence that the feature is perceptually valid or source-specific. The next validation gate is to run the full test suite and repeat the level-only and matched movement/geometry/width audits against the corrected extractor. Existing feature datasets and model results should not be silently mixed across the old and corrected measurement behavior.
