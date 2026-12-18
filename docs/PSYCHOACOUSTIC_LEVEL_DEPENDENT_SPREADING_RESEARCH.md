# Level-Dependent Spreading Research — Candidate Evaluation

Status: literature review and design gate only. No level-dependent preset or implementation is approved.

## Objective

Evaluate whether a source masker should use a spreading profile that changes with masker level, rather than the current level-independent Schroeder curve. This work must remain outside the audio callback. No coefficients are inferred from normalized PCM power alone, and no candidate is treated as perceptual truth merely because its equation can be reproduced.

## Candidate A — two-slope Bark-domain spreading

Bosi and Goldberg, *Introduction to Digital Audio Coding and Standards*, chapter 7, describe a first-approximation triangular spreading function derived from narrow-band-noise masking data:

\[
10\log_{10} F(\Delta z,L_M)
=
\left[-27+0.37\max(L_M-40,0)\,\theta(\Delta z)\right]|\Delta z|
\]

where \(\Delta z=z_{maskee}-z_{masker}\), \(L_M\) is masker sound-pressure level in dB SPL, and \(\theta\) is zero for negative \(\Delta z\) and one for positive \(\Delta z\). In this convention, positive separation means the maskee is above the masker in frequency. The high-frequency-side slope therefore becomes shallower as masker SPL increases, while the opposite side retains the -27 dB/Bark slope in this approximation.

Source attribution: Marina Bosi and Richard E. Goldberg, *Introduction to Digital Audio Coding and Standards* (Springer, 2003), chapter 7, “Psychoacoustic Models for Audio Coding.” The publisher record confirms the book, authors, and edition metadata: https://link.springer.com/book/10.1007/978-1-4615-0327-9. A separate technical thesis reproduces this two-slope parameterization and explicitly identifies masker level in dB SPL: https://repository.gatech.edu/server/api/core/bitstreams/938ab386-490b-488c-a44d-fb651696853e/content#page=23. The publisher preview is access-restricted, so the equation should be treated as a literature-derived candidate pending direct page-level verification against an authorized copy. It is presented as a first approximation, not a complete auditory model.

### Important constraints

- The equation requires masker level in dB SPL. Current Psychic Bark powers are normalized digital mean-square values; they cannot be substituted for SPL.
- A device-specific electroacoustic calibration is required before deriving \(L_M\) from digital samples. Without it, this candidate must abstain from level-dependent evaluation.
- The step-function convention at exactly zero separation must be explicitly defined in code and tests; the same-band case should be handled as the centre/peak convention rather than accidentally assigned a side slope.
- The published triangular approximation is based on narrow-band-noise masking observations. It must not be assumed valid for tonal maskers, arbitrary music, transient maskers, or all listening conditions.
- The equation specifies a dB spreading contribution. Conversion to the current linear-power accumulation model requires a carefully documented reference and normalization. Do not silently exponentiate and call the result a calibrated energy transfer matrix.

## Candidate B — frequency- and level-dependent triangular spreading

The NTIA WASPAA 1995 paper examines multiple spreading functions, including a frequency- and level-dependent triangular model. Its reported form for a masker at frequency \(f\), level \(L\), and Bark displacement \(\Delta\) is:

\[
E_i(b+\Delta)=
\begin{cases}
L+25\Delta, & \Delta\leq 0,\\
L-(24-0.2L+230/f)\Delta, & \Delta\geq 0.
\end{cases}
\]

The source describes \(L\) as masker level in dB SPL and \(f\) as masker frequency in Hz. The formula is asymmetric and its high-frequency slope depends on both level and masker frequency. The same paper discusses tonal/noise analysis and alternative spreading functions; that context matters when comparing it with a simple per-band gain.

Source: “waspaa95.PDF,” NTIA publication, *Proceedings of the 1995 IEEE Workshop on Applications of Signal Processing to Audio and Acoustics*, available at https://its.ntia.gov/publications/download/waspaa95.pdf.

This candidate is not selected. Its frequency dependence and assumptions must be checked against the original paper's full definitions, units, and normalization before any implementation.

## Why the existing per-masker adjustment is not yet a level-dependent model

The new `masker_strength_db[24]` field is only an explicit input hook. It scales the source contribution before summation. It does not change the shape of the spreading curve with Bark separation. A true level-dependent spreading model changes the contribution as a function of both source masker level and target-minus-source Bark separation.

Therefore:
- Do not populate `masker_strength_db` from a guessed function of normalized digital power.
- Do not describe the adjustment vector as a level-dependent spreading model.
- Preserve both Schroeder candidates as fixed, level-independent baselines.
- A future implementation should calculate or select a per-masker profile on the analysis worker, with bounded work and no callback allocation or synchronization.

## Required gates before implementation

1. Obtain and record the complete primary-source equation, definitions, experimental masker class, frequency range, level range, and listening conditions.
2. Resolve SPL calibration. If unavailable, mark level-dependent output unavailable; do not substitute dBFS.
3. Decide whether the API needs a per-masker level plus a spreading function, a per-masker 24-element row, or a compact parameterization. The representation must preserve the equation's asymmetry and frequency dependence where required.
4. Define the exact zero-separation convention, finite-band integration method, dB-to-linear conversion, and normalization.
5. Write a slow independent reference that evaluates the source equation directly, not through the production helper.
6. Test monotonicity and expected broadening/narrowing over the source's valid SPL domain, plus edge cases and invalid calibration.
7. Compare candidate A, candidate B, and fixed Schroeder on synthetic narrow-band-noise profiles. These are equation-behaviour tests, not perceptual validation.
8. Keep tonal/noise classification separate and uncertain until an independently validated estimator exists.
9. Keep the feature diagnostic/shadow-only. No production EQ, gain, headroom, or masking decisions may depend on it.

## Independent mathematical reference (test-only)

`tests/psychoacoustic_level_dependent_reference_tests.cpp` now contains a deliberately isolated direct implementation of Candidate A's published equation. It has no dependency on production masking code and accepts only explicitly hypothetical dB SPL values. CMake registers it as `psychoacoustic_level_dependent_reference_tests`.

The checks cover fixed downward-side slope, the 40 dB SPL breakpoint, the level-dependent upward-side slope, zero-separation peak convention, linear-in-Bark dB behavior for fixed level, and the dB-to-linear-power ratio conversion. Checkpoints at hypothetical masker levels 20, 40, 60, 80, and 100 dB SPL verify the equation's directional behavior. These are algebraic regression checks only; they do not establish the source model's full experimental validity range, acoustic calibration, perceptual accuracy, or applicability to Psychic audio.

No production API, runtime coefficient generation, SPL estimator, preset, or audio-path behavior has been added.


### Finite-band integration reference (test-only)

The independent reference test now also evaluates Candidate A across pairs of unit-width Bark intervals. It uses a 128 × 128 composite midpoint grid over target and masker Bark positions, applying the direct equation at each pair and averaging the resulting linear-power ratios. This deliberately differs from the 8-point Gauss–Legendre method used for the existing, level-independent Schroeder candidate.

The checks verify:

- Increasing hypothetical masker SPL increases the integrated contribution on the positive-separation side.
- The negative-separation side remains invariant with masker level in this equation.
- Same-band integration is level-dependent because the band pair spans both sides of zero separation.
- Finite-band averages differ from centre-sampled responses.
- Selected values agree with a finer 256 × 256 midpoint reference within stated numerical tolerances.

This is a numerical integration and equation-behaviour test only. The uniform-within-band assumption is not a statement about actual within-band spectral energy distribution. The integration does not validate the psychoacoustic approximation, its experimental domain, SPL calibration, or conversion into Psychic's production threshold model. No level-dependent production matrix or API has been added.

## Current decision

Continue source verification and mathematical/API design only. Do not implement either level-dependent equation in the live masking engine. The missing acoustic SPL calibration is a hard blocker for feeding actual Psychic digital signals into these equations with meaningful level values. The independent oracle may be extended with additional equation checks using explicitly labelled hypothetical SPL inputs, but those tests must not be presented as listening-system calibration or perceptual validation.


## Candidate C — PEAQ FFT-ear-model frequency spreading (reference architecture)

A more complete comparison point is the FFT-based ear model described in ITU-R Recommendation BS.1387 (PEAQ) and examined in P. Kabal, *An Examination and Interpretation of ITU-R BS.1387: Perceptual Evaluation of Audio Quality* (McGill University, version 2, 2003-12-08). Kabal explicitly notes that parts of BS.1387 are underspecified and that additional interpretation is required; this report is an implementation analysis, not a substitute for the normative recommendation.

The PEAQ FFT-ear-model formulation is materially richer than Candidate A:

- It uses a level- and frequency-dependent triangular spreading function. In Kabal's discrete Bark formulation, the lower-side slope is fixed, while the upper-side slope depends on masker centre frequency and masker energy.
- Each masker spreading function is normalized to unit area in the power domain.
- The spread response is accumulated in a 0.4-power domain, then raised back by (1/0.4).
- A further target-band normalization is applied so a flat unit-energy input remains flat after spreading.
- The broader ear model also includes outer/middle-ear weighting, internal noise, and temporal spreading. These stages are distinct from the frequency-spreading kernel and should not be silently conflated with it.

The equations are documented in Kabal's Sections 2.8 and Appendix B, especially Eqs. (19)–(24) and (166)–(170). The report states that the source Bark energy is level-dependent, and that the positive-separation slope also depends on masker centre frequency. It also describes the 0.4-power combination and both normalization stages. Source: https://www.mmsp.ece.mcgill.ca/Documents/Reports/2002/KabalR2002v2.pdf

### Why PEAQ is not a drop-in Psychic preset

PEAQ's FFT ear model uses a different analysis contract: 48 kHz input, 2048-sample frames with 50% advance in the described model, a PEAQ-specific Bark mapping (z=7,\mathrm{asinh}(f/650)), and fractional critical bands of 0.25 Bark (Basic) or 0.5 Bark (Advanced). Psychic currently uses a Zwicker Bark mapping and 24 nominal one-Bark bands. The frequency scales, band geometry, level reference, model exponents, and normalization therefore cannot be transplanted as a 24×24 matrix without a deliberate derivation and validation.

PEAQ is an objective audio-quality measurement model, not a universal perceptual masking oracle. Kabal also documents ambiguities in BS.1387 and interpretation differences. Its value here is as a well-described comparison architecture and a source of testable design questions—not as proof that reproducing the equations will produce perceptually accurate masking for Psychic's intended tasks.

### Consequence for the design

Do not implement Candidate C by copying its coefficients into `MaskingModelConfig.spreading_weights`. If Psychic pursues this family, first specify which parts are in scope (frequency spreading only, or the larger ear-model stages), define a valid SPL/energy reference, reconcile the Bark coordinate and band discretization, implement both normalizations, and independently verify the nonlinear 0.4-power accumulation. The computation must remain on the analysis worker and diagnostic/shadow-only until validated.

Candidate C is therefore a reference architecture for further study, not an approved production or research preset. No PEAQ code or coefficients have been added to Psychic.

## Updated source-audit decision

Candidate A's two-slope equation is corroborated in Marina Bosi's university lecture material, which attributes it to reference [41] and describes it as a first approximation derived from narrow-band-noise masking data. This improves equation-level provenance, but the lecture's reference [41] must still be resolved to its primary experimental source before treating the approximation's experimental domain as fully established. The lecture also explicitly notes that masking-curve shape depends on masker frequency and whether the masker is tonal or noise-like, and that noise-like maskers can produce greater masking.

Candidate C provides a separately documented, richer level-/frequency-dependent alternative, but it uses a different Bark mapping, band grid, nonlinear summation, and normalization. It is not interchangeable with Candidate A. Candidate B (NTIA WASPAA 1995) remains a third distinct family and needs its own complete source/definition audit.

**Current decision:** do not add a level-dependent runtime model yet. The calibration layer now provides a fail-closed host-side conversion boundary, but no real electroacoustic calibration profile or device-state integration exists. The next technical gate is a source-and-model comparison with explicit input/output units, reference level, frequency scale, masker class, normalization, and valid domain. Only after that comparison should we select a model family and design its API. All candidates remain research-only.


## Source-audit follow-up

A source-grounded comparison of the Bosi–Goldberg approximation, Voran/NTIA TRIFL, and the PEAQ FFT ear-model spreading stage is recorded in [Psychoacoustic Model Selection Audit](PSYCHOACOUSTIC_MODEL_SELECTION_AUDIT.md). The audit verifies the Bosi–Goldberg equation in the book itself and clarifies that it is explicitly a first approximation based on narrow-band-noise data. It also records the distinct masker-frequency dependency and audio-program comparison scope of TRIFL, and the per-masker/per-target normalization plus 0.4-power synthesis required by PEAQ.

The audit does not select a winner. The current fixed linear-power matrix API cannot faithfully represent all these model families. No new model implementation is approved; the next software step should be a model-neutral worker-side interface design, not a new coefficient preset.
