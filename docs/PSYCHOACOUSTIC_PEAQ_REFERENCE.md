# PEAQ-Style Spreading Reference — Research Test Target

Status: isolated mathematical reference only. This is not a complete PEAQ implementation, not a normative BS.1387 implementation, and not a perceptually validated Psychic model.

## Boundary and safety

The implementation lives only under tests and is not linked into dsp_engine. It does not receive live audio, dBFS values, dB SPL values, device state, or calibration profiles. Its input type is explicitly named PeaqCalibratedEnergyInput to prevent accidental substitution of Psychic's normalized PCM power or acoustic SPL conversion. No conversion into this domain is implemented.

The callback, playback path, existing 24-band masker, and production dependencies are unchanged. The reference uses standard-library vectors and is intended for offline test execution only; its allocations make it unsuitable for any real-time path.

## Implemented equations

For a uniformly spaced caller-supplied Bark grid, with source masker index l, target index i, step Δz, and masker centre frequency f_c[l], the unnormalized dB spreading response is:

- i ≤ l: 27 (i-l) Δz
- i > l: [-24 - 230/f_c[l] + 2 log10(E[l])] (i-l) Δz

The dB response is converted to linear power. Each masker column is normalized over the finite target grid so its discrete area, including Δz, is one. The normalized matrix is stored row-major as target × masker.

The multi-masker excitation reference computes:

E_s[i] = (sum_l (E[l] S(i,l,E[l]))^0.4)^(1/0.4) / B_s[i]

where B_s[i] is computed from the same finite grid and per-masker normalization with unit reference energy E0=1:

B_s[i] = (sum_l S(i,l,E0)^0.4)^(1/0.4)

This makes a flat unit-energy input produce a flat unit excitation pattern on the exact same grid. It is a deliberate invariant of this discrete reference implementation.

## Important scope limits

- The test grid is synthetic, uniform in quarter-Bark steps, and uses the inverse PEAQ Bark mapping only to generate test frequencies. It is not asserted to be the normative 109-band Basic or 55-band Advanced grid.
- The finite target support truncates each masker spreading curve. Unit-area normalization is therefore relative to the supplied finite grid, not an infinite-frequency response.
- The discrete area convention explicitly multiplies the sum by Δz. The same convention is used consistently for normalization and tests.
- The implementation covers the spreading, per-masker normalization, target normalization, and 0.4-power synthesis portion only. It does not implement PEAQ input calibration/loudness scaling, outer/middle-ear weighting, internal noise, FFT ear-band analysis, masking index, objective difference model, or the complete BS.1387 pipeline.
- Kabal's document is a technical interpretation of BS.1387, not the normative standard, and discusses underspecification/interpretation choices.
- Passing tests verifies the coded equations and declared discrete invariants only. It does not validate human masking thresholds, music behaviour, or general perceptual quality.

## Tests

The registered test target checks:
- unit discrete area for every masker column;
- flat unit-energy preservation after target normalization and nonlinear synthesis;
- level-dependent change in the upward spreading shape;
- deterministic repeated output;
- invalid energy rejection and output reset.

The tests deliberately do not assert that PEAQ is superior to the existing Schroeder candidates or appropriate as Psychic's final model.

## Source

P. Kabal, *An Examination and Interpretation of ITU-R BS.1387: Perceptual Evaluation of Audio Quality*, version 2, McGill University, 2003. This source is an interpretation and implementation analysis, not the normative ITU-R recommendation. The source audit and model-selection caveats are recorded in [Psychoacoustic Model Selection Audit](PSYCHOACOUSTIC_MODEL_SELECTION_AUDIT.md).


## Independent numerical cross-checks

The test file now contains a separate scalar oracle. It evaluates the spreading response through an exponential/logarithm form rather than calling the implementation's helper, independently constructs every normalized target-by-masker coefficient, and independently evaluates the nonlinear excitation pattern.

Three deterministic energy profiles are checked coefficient-by-coefficient and output-by-output. Tolerances are explicit and scale-aware. Additional edge tests cover very small positive energy, overflow from an extreme but finite energy, and rejection of a nonuniform Bark grid. The overflow case must return numerical_failure and leave the output empty.

These are independent implementations of the same documented discrete equations, not independent experimental evidence or a validation against a normative reference executable. The oracle shares the published equation interpretation and the finite-grid convention by design.
