# Matched multi-recipe mixture factorial audit

## Purpose

The existing movement/geometry/width factorial is genuinely paired within one two-source harmonic-plus-noise recipe. It is useful, but it cannot establish whether those effects persist across different source recipes, source counts, or relative source levels.

This extension crosses those nuisance conditions while keeping every counterfactual contrast matched on source seed, source recipe, source count, baseline geometry, relative levels, and all factors other than the one being changed.

## Design

The audit includes:

- Source recipes: two-source harmonic+noise, two-source harmonic+percussive, and three-source harmonic+noise+percussive.
- Geometry separations: 0.2, 0.6, and 1.0.
- Motion: all stationary, source 0 moves by 0.2, and all sources move by 0.2.
- Width transform: 0.0 and 0.6.
- Relative level profiles: balanced sources, and source 0 held 12 dB below the others. The level profile is fixed across the static and moving counterfactuals, so movement effects are not confounded by a level change.
- At least six paired seeds per design cell; the workflow runs two independent eight-seed replications.

The full primary design contains 864 rendered scenes (8 seeds x 3 recipes x 2 level profiles x 3 geometries x 3 motion conditions x 2 width conditions). Each movement, geometry, and width contrast is paired within its fixed nuisance stratum.

## Method and privacy

The matched_mixture_factorial_audit script sends only rendered WAV paths to the audio feature extractor. Construction controls are never passed to extraction. Audio and per-scene feature rows live only in a temporary directory and are deleted. The uploaded artifacts contain aggregate paired feature deltas only. No model is fitted, no threshold is selected, and no production feature or model is changed.

## Interpretation limits

This is a synthetic construction-identifiability audit. It can reveal whether the current audio-derived features respond to movement distinctly from tested geometry, width, recipe, source-count, and relative-level changes in this renderer. It does not establish perceptual movement recognition, source separation, real-recording transfer, or calibrated confidence. Procedural source families and the renderer remain simplified.

A feature should not be promoted merely because its movement effect is large. Compare movement and nuisance effects within the same feature and matched stratum, inspect uncertainty and replication consistency, and retain explicit abstention when the signal is ambiguous.

## Promotion decision

No model training or feature promotion is authorized by this audit alone. If candidate movement features remain stable across recipes and nuisance strata, the next gate is an independent rights-cleared listening benchmark. If they fail, improve source attribution or frequency/time-resolved measurements before attempting another movement regressor.


## Completed run: aggregate findings (2026-12-23)

The primary 864-scene run and the independent 864-scene seed replication both completed successfully (8 paired seeds per cell in each run). The workflow's unit tests, primary factorial, independent replication, aggregate report generation, and artifact retention all passed. Main CI also passed on the same code commit. These are experiment-execution results, not model-accuracy scores.

### What replicated

Across both runs and all three source recipes, the strongest movement-sensitive measurements were temporal/spread features: `ild_std_db`, `ild_range_db`, `ild_linear_slope_db_per_s`, `pan_position_std`, and `pan_position_p90_p10_range`. Their movement contrasts were consistently non-zero in most matched strata. For example, the median normalized movement effect for `pan_position_p90_p10_range` across all strata was 45.46 in the primary run and 43.55 in the independent replication; `ild_linear_slope_db_per_s` was 73.61 and 56.94 respectively. The normalization is the median absolute paired delta divided by 1.4826 times baseline MAD; it is a descriptive within-feature sensitivity scale, not a calibrated score or a perceptual threshold.

### What did not separate cleanly

Static geometry also moves several of these same measurements. Across runs, `ild_std_db` geometry sensitivity was comparable to movement sensitivity (primary normalized medians 61.62 vs 60.70; independent 74.65 vs 60.06). By contrast, `pan_position_p90_p10_range` and `ild_linear_slope_db_per_s` showed a more favorable movement-to-geometry contrast in this renderer, but neither is proven selective in real mixtures. Stereo width strongly affected M/S ratio and interchannel correlation, as expected, and also contaminated several ILD-derived measurements.

### Recipe dependence

Movement sensitivity varied substantially by recipe. The three-source harmonic+noise+percussive recipe had notably weaker normalized effects for several candidate movement features than the two-source recipes in both replications. The harmonic+percussive recipe produced very large normalized movement effects for some features, indicating that baseline variability and source recipe strongly influence apparent sensitivity. This is direct evidence against treating one pooled movement score as recipe-invariant.

### Decision

- Keep current production features and models unchanged; no feature promotion and no new regressor.
- Treat ILD/pan temporal spread as candidate movement evidence only when geometry and width uncertainty are represented explicitly.
- Do not use global `pan_total_variation` as the primary movement signal: its movement effect was comparatively small and recipe-dependent.
- Next technical experiment should test source-attributed and frequency-band/time-resolved spatial trajectories, with explicit static-geometry and width counterfactuals. A single aggregate stereo trajectory cannot reliably identify which source moved in a multi-source mix.
- In parallel, the perceptual gate remains necessary: rights-cleared real recordings, blind human labels, inter-reviewer agreement, and an explicit “unclear / not observable” option.

### Scope and caveats

Both reports contain aggregate paired feature deltas only; no WAVs or per-scene feature rows were retained, no model was fitted, no threshold was selected, and no production feature was changed. Construction labels describe only renderer settings. The two seed runs establish repeatability within this procedural renderer, not independent real-world validation or perceptual accuracy.
