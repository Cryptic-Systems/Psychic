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
