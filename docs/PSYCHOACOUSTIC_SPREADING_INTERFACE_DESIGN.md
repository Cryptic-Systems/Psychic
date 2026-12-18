# Psychoacoustic Spreading Interface — Design Proposal

Status: interface design only. No runtime API or model implementation is approved.

## Purpose

Provide a stable boundary for comparing multiple spreading-model families without forcing their different physical units, Bark grids, normalization, and multi-masker synthesis rules into the current fixed 24×24 linear-power matrix.

This interface belongs on the analysis worker. It must never run in the audio callback. The current Schroeder point-sampled and band-integrated matrices remain unchanged as level-independent baselines.

## Non-goals

- No SPL inference from digital power without a valid acoustic calibration profile.
- No adoption of the PEAQ nominal 92 dB SPL full-scale assumption as a Psychic default.
- No implicit conversion between dBFS, dB SPL, and PEAQ calibrated energy.
- No tonality/noisiness classification in this interface.
- No absolute hearing threshold, temporal masking, binaural masking, loudness, EQ, gain, bass, or headroom decisions.
- No allocation, locks, I/O, logging, or dynamic model construction in a real-time callback.
- No claim of perceptual validity from equation tests.

## Core separation

The interface separates four operations that the current masking primitive combines too loosely:

1. **Input-domain validation:** establish whether the masker level is available in the exact domain required by the selected model.
2. **Single-masker spreading:** evaluate one masker against target positions/band geometry.
3. **Multi-masker synthesis:** combine source contributions using the selected model's exact synthesis rule.
4. **Masking-index/threshold stage:** convert an excitation pattern into a masking threshold only when a separately specified model supplies that operation.

A spreading function alone returns an excitation contribution. It must not be labelled a masking threshold.

## Proposed conceptual data types

### Model identity

A model descriptor is immutable and versioned:
- family: BosiGoldbergTwoSlope, VoranTrifl, PeaqFftEarModel, or a future explicitly named model;
- model version and provenance identifier;
- Bark mapping identifier and parameters;
- source-supported frequency and level domain;
- masker class assumptions;
- band geometry and integration convention;
- per-masker normalization rule;
- synthesis exponent and aggregation domain;
- explicit list of omitted stages.

Unknown model identifiers or unsupported versions fail closed.

### Level domain

Use a tagged value, never a bare double:

- NormalizedDigitalPower: normalized PCM mean-square power; dBFS convention is Psychic's documented RMS/power convention.
- CalibratedDbSPL: dB SPL derived from a currently valid, compatible acoustic calibration profile.
- PeaqCalibratedEnergy: energy in the specific calibrated scale expected by the PEAQ model implementation.

A model declares exactly one accepted level domain. The caller cannot silently convert one tag into another. Bosi–Goldberg and TRIFL require calibrated dB SPL. PEAQ requires its own calibrated energy path and preprocessing contract; do not assume a generic SPL scalar is equivalent.

Every calibrated input carries a calibration/profile identity and validity result. The spreading evaluator rechecks the identity and model compatibility; it does not trust an unverified boolean supplied by an arbitrary caller.

### Masker descriptor

One source masker contains:
- source Bark coordinate in the model's Bark scale;
- physical centre frequency in Hz;
- tagged level-domain value;
- source-band validity;
- source band geometry or a reference to immutable precomputed geometry;
- optional masker-class tag only when a separately validated classifier supplies it, otherwise unknown.

Frequency is retained even for a model that currently ignores it. This avoids losing information in a shared representation and allows explicit validation of model-specific requirements.

### Target geometry

Targets are supplied as:
- target Bark coordinate for point evaluation, or
- lower/upper Bark edges for finite-band integration.

The geometry must identify its Bark mapping. A Psychic Zwicker Bark coordinate cannot be silently interpreted as PEAQ's 7 asinh(f/650) coordinate. Any conversion is explicit and performed from Hz using the destination mapping.

### Single-masker result

A result contains:
- model/version identity;
- target validity mask;
- contribution values;
- tagged output domain;
- normalization metadata;
- status: valid, unsupported_level, unsupported_frequency, invalid_calibration, invalid_geometry, numerical_failure, or not_observable.

No output values are consumed when status is not valid. Failure resets output deterministically.

Output domains remain model-specific:
- Bosi–Goldberg and TRIFL produce excitation levels in their SPL-referenced dB formulation.
- PEAQ produces contributions in its calibrated energy/spreading representation.

Do not force these into one untagged linear-power array.

### Multi-masker synthesis

Synthesis is a separate operation selected by the model descriptor. Candidate rules include:
- linear power sum (p=1);
- generalized p-synthesis;
- PEAQ's 0.4-power accumulation plus target normalization.

The exponent alone is not enough: the input contribution domain, per-masker normalization, target normalization, and final output domain are part of the synthesis contract. A synthesis operation rejects mismatched domains or model identities.

## Proposed call flow

1. Worker receives an immutable analysis snapshot and a calibration snapshot.
2. Model adapter validates model version, Bark geometry, source frequency and level domain.
3. Worker builds bounded masker descriptors from the analysis representation. This step must not pretend that a Bark-band total is equivalent to a narrow-band noise masker if the model's derivation requires a narrower spectral component.
4. Adapter evaluates one masker over the bounded target set.
5. Model-specific synthesis combines contributions and returns an excitation pattern.
6. A separate masking-index/threshold adapter may run only if its own provenance, inputs, and validity gates are satisfied.
7. Publish an immutable diagnostic result with age, validity, model provenance, calibration identity, and abstention reason.

The model adapter does not acquire locks, allocate, or access devices. All geometry and lookup tables are constructed before processing begins. Worker-side bounded scratch buffers are preallocated.

## Boundedness and real-time isolation

The callback remains unchanged. It may only feed the existing bounded capture/ring path. The analysis worker performs all spreading and synthesis.

For a maximum of 24 Psychic source bands and 24 targets, a naive 24×24 evaluation is bounded, but the final PEAQ-style interface may need more than 24 fractional bands. The maximum source/target counts must therefore be explicit in configuration, checked before processing, and never derived from untrusted runtime data.

Precompute Bark geometry, fixed quadrature nodes, and any model-independent constants during configuration. Per-frame work must have a documented upper bound. No dynamic allocation or lazy initialization is permitted in the processing loop.

## Required invariants

- Model identity, level domain, Bark mapping, geometry, normalization, synthesis, and output domain must match exactly.
- No model consumes a stale, missing, incompatible, or unconfirmed calibration.
- Unsupported level/frequency regions return an abstention status, not extrapolated coefficients.
- Zero-power input has an explicit status and cannot be converted into negative infinity and then fed through undefined arithmetic.
- Partial/unsupported bands cannot contribute merely because stale array storage contains a number.
- All intermediate and final values are finite and within declared numerical domains.
- The same immutable inputs produce deterministic outputs within a declared floating-point tolerance.
- Failure leaves a fully reset result; no partial output is published.
- Synthetic equation tests are labelled mathematical verification, not perceptual validation.

## Test architecture before implementation

1. Compile-time/type tests for incompatible level-domain and output-domain combinations.
2. Independent scalar oracles for each model equation.
3. Single-masker direction and frequency-dependency tests.
4. Level sweep tests over only the source-supported domain.
5. Finite-band integration against an independent, slower quadrature method.
6. Per-masker normalization tests (unit-area invariant where required).
7. Target normalization tests (flat unit input invariant where required).
8. Multi-masker synthesis tests for p=1 and p=0.4, including scale and permutation properties.
9. Invalid/stale/mismatched calibration abstention tests.
10. Unsupported frequency/level, partial band, silence, NaN, infinity, overflow and underflow tests.
11. Determinism tests across repeated runs and supported compiler configurations.
12. Worker timing/memory/allocation instrumentation, separate from correctness CI; no callback integration until measured.
13. Controlled listening/detection evaluation after the software/equation gates, with human labels stored separately from synthetic construction truth.

## Decision requested at the next milestone

Review this interface design before writing runtime code. The most important choice is whether the first implementation target should be:

- a generic model-neutral interface plus one fully specified candidate adapter; or
- a PEAQ-style reference adapter because it forces the interface to represent calibration, per-masker normalization, target normalization, and nonlinear synthesis.

The recommended engineering path is the second for architectural completeness, but keep it strictly research-only and do not claim that PEAQ is the perceptually correct model for Psychic's intended applications.
