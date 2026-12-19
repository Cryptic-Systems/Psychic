# Psychoacoustic Model Selection — Source Audit

Status: source-grounded comparison and design decision. No new runtime model or preset is approved.

## Executive decision

Do not select a single level-dependent spreading equation for implementation yet. The three candidates describe related but non-equivalent model families:

1. Bosi–Goldberg two-slope Bark approximation: compact, level-dependent, based on narrow-band-noise excitation/masking observations, but a first approximation and not frequency-dependent.
2. Voran/NTIA TRIFL: level- and masker-frequency-dependent triangular excitation spreading, compared against other algorithms on audio-program material; still only one candidate in a wider algorithm comparison.
3. PEAQ FFT ear-model spreading: level- and frequency-dependent with per-masker area normalization, nonlinear 0.4-power-domain synthesis, target normalization, and a specific loudness-calibrated energy scale.

The current Psychic API (a fixed 24×24 linear-power spreading matrix plus linear-power summation) cannot faithfully represent all three. The next implementation should therefore not be a coefficient preset. First design a model-neutral, worker-side interface that keeps source masker level, masker frequency, Bark geometry, normalization, synthesis exponent, and validity/abstention explicit. Implement only after that interface is independently testable.

## Source audit

### A. Bosi–Goldberg two-slope approximation

**Source checked:** Marina Bosi and Richard E. Goldberg, *Introduction to Digital Audio Coding and Standards*, chapter 7, §4, “Models for the Spreading of Masking,” around printed page 185. The examined copy identifies the 2003 Springer/Kluwer edition and DOI 10.1007/978-1-4615-0327-9.

The text explicitly calls the triangular curve a “first approximation” and says it is based on narrow-band-noise masking data. With
\[
\Delta z=z_{maskee}-z_{masker},
\]
it gives
\[
10\log_{10}F(\Delta z,L_M)
=\left[-27+0.37\max(L_M-40,0)\theta(\Delta z)\right]|\Delta z|,
\]
where \(L_M\) is masker SPL in dB and \(\theta\) is 0 for negative separation and 1 for positive separation. Positive separation means the maskee is at a higher frequency than the masker.

**Strengths:** compact equation; direct SPL dependency; explicit direction convention; useful algebraic oracle and baseline for narrow-band-noise excitation behaviour.

**Limitations:** no masker-frequency term; the source itself labels it a first approximation; it does not provide a complete masking-threshold algorithm; it does not specify Psychic's Bark-band integration or our current linear-power synthesis. The chapter discusses important masker-class differences elsewhere: tonal and noise-like maskers do not produce identical masking, and frequency affects masking curves. This two-slope curve must not be represented as a universal music masker model.

**Primary-source caveat:** the chapter's discussion is grounded in psychoacoustic measurement literature, including Zwicker and Fastl. The chapter text and equation are verified, but a full primary-study audit of the exact dataset and experimental conditions behind the fitted coefficients is still open. Treat equation provenance as verified at book level, not as a completed meta-analysis of its underlying experiments.

### B. Voran / NTIA TRIFL

**Source checked:** Stephen Voran, “Observations on Auditory Excitation and Masking Patterns,” Proceedings of the 1995 IEEE Workshop on Applications of Signal Processing to Audio and Acoustics, NTIA/ITS.N3.

The paper defines the frequency- and level-dependent triangular candidate TRIFL. For a masker at Bark coordinate \(b\), frequency \(f\) Hz and level \(L\) dB SPL, the contribution at \(b+\Delta\) is
\[
E_i(b+\Delta)=
\begin{cases}
L+25\Delta, & \Delta\leq0,\\
L-(24-0.2L+230/f)\Delta, & \Delta\geq0.
\end{cases}
\]
The same paper constructs frequency-independent and level-independent variants for comparison, and considers other spreading functions, masking indices, tonality analysis, and synthesis exponents.

**Strengths:** explicit masker frequency and SPL dependencies; source directly compares model outputs on audio-program material rather than only isolated tones/noise; useful to characterize approximation differences.

**Limitations:** the paper explicitly says correctness/appropriateness of the compared algorithms is outside its scope. It is not a single validated ground-truth model. Its analysis used a particular Bark mapping b=6 asinh(f/600), quarter-Bark intermediate representation, 44.1 kHz program material and a 512-sample Hamming-windowed FFT. It uses a separate masking-index stage and synthesis stage; the spreading equation alone is an excitation contribution, not the final masking threshold. Its source level is dB SPL, not dBFS.

### C. PEAQ / ITU-R BS.1387 FFT ear model

**Source checked:** P. Kabal, *An Examination and Interpretation of ITU-R BS.1387: Perceptual Evaluation of Audio Quality*, McGill University, version 2, 2003-12-08. This is a detailed technical interpretation of PEAQ, not the normative standard itself. Kabal warns that BS.1387 is underspecified and that some parts admit alternate interpretations.

The FFT ear model uses:
- 48 kHz input and 2048-sample frames with 50% advance in the described model;
- Bark mapping z=7 asinh(f/650);
- 109 quarter-Bark bands in Basic or 55 half-Bark bands in Advanced, covering 80 Hz to 18 kHz;
- loudness scaling that maps digital input into a psychoacoustic energy scale;
- outer/middle-ear weighting and an internal-noise contribution before frequency spreading.

Its triangular spreading response is level- and masker-frequency-dependent. In Kabal's discrete formulation:
\[
S_{dB}(i,l,E)=
\begin{cases}
27(i-l)\Delta z, & i\le l,\\
\left[-24-\frac{230}{f_c[l]}+2\log_{10}(E)\right](i-l)\Delta z, & i\ge l.
\end{cases}
\]
Here l is the source masker band, i the target band, f_c[l] the masker centre frequency, and E the masker energy in the PEAQ model's calibrated scale.

This is not just a matrix of raw weights. Kabal specifies:
1. Per-masker normalization A(l,E), making each spreading function unit area in the power domain.
2. Conversion from dB spreading to linear power.
3. Combination of masker contributions in the 0.4-power domain:
\[
E_s[i]=\frac{1}{B_s[i]}\left(\sum_l(E[l]S(i,l,E[l]))^{0.4}\right)^{1/0.4}.
\]
4. A separate target-band normalization B_s[i], defined for a unit reference input so a flat unit-energy distribution remains flat after spreading.

**Calibration warning:** the PEAQ model includes a loudness scaling factor. Kabal describes a nominal full-scale sine SPL assumption of 92 dB SPL in the absence of other information, while also discussing calibration details and limitations. That is a PEAQ model convention, not a measured electroacoustic calibration for Psychic hardware. We must not adopt 92 dB SPL as a Psychic default. Our own calibration contract remains mandatory.

**Strengths:** explicit model structure, masker-level and masker-frequency dependency, normalization and nonlinear synthesis fully described in the technical interpretation; useful architecture reference and source for independent equation-level tests.

**Limitations:** it is an objective audio-quality model, not a universal masking oracle. It uses a different Bark scale, much finer bands, different input scaling, outer/middle-ear weighting, internal noise and nonlinear synthesis. Porting only its spreading coefficients into Psychic would be mathematically inconsistent. Kabal also records underspecification and interpretation issues in the underlying standard.

## Cross-candidate comparison

| Property | Bosi–Goldberg | NTIA TRIFL | PEAQ FFT ear model |
|---|---|---|---|
| Masker SPL dependency | Yes | Yes | Yes, via calibrated energy |
| Masker frequency dependency | No | Yes | Yes |
| Masker class dependency | Underlying data narrow-band noise | Separate analysis/tonality alternatives discussed | Ear-model path, not a complete tonal/noise classifier |
| Bark scale | Bark separation; mapping must be declared | 6 asinh(f/600) | 7 asinh(f/650) |
| Band grid in source | Continuous/triangular approximation | 0.25-Bark intermediate grid | 0.25 Bark Basic / 0.5 Bark Advanced |
| Per-masker normalization | Not specified by this equation | Not specified by this equation | Unit-area power normalization |
| Multi-masker synthesis | Not specified by this equation | Separate synthesis family; p varies by algorithm | 0.4-power synthesis plus target normalization |
| Output represented by spreading stage | Excitation contribution | Excitation contribution | PEAQ excitation pattern |
| Can directly populate current Psychic matrix? | No, requires level-dependent generation and domain mapping | No, additionally requires masker-frequency dependency | No, requires different band grid, calibration, normalization and nonlinear synthesis |

## What this means for Psychic

The current masking routine sums linear powers using
\[
T_i=\max\left(A_i,\sum_l P_l W_{i,l}\right)
\]
with a global offset and optional per-masker dB gain. This is a useful generic mathematical primitive, but it is not a faithful implementation of any of the three candidates above.

In particular:
- A per-masker scalar gain cannot represent a spreading profile whose shape changes with masker level and frequency.
- A fixed 24×24 matrix cannot encode a continuously changing per-masker shape unless it is regenerated for each frame or replaced with a richer representation.
- PEAQ's 0.4-power synthesis and normalization cannot be emulated by simply adjusting the existing matrix weights.
- An excitation pattern is not automatically a masking threshold. The masking-index/threshold stage and absolute threshold are separate model components.
- Digital Bark power cannot be treated as dB SPL without a valid calibration profile for the active acoustic path.

## Recommended next implementation boundary

If proceeding to implementation, introduce a separate, model-neutral **spreading evaluation interface** on the analysis worker. It should make these inputs explicit:
- source masker Bark position and physical centre frequency;
- target Bark position or target band geometry;
- masker level domain and value, with a required validity/calibration token for SPL-based models;
- selected model family and version/provenance identifier;
- band integration convention;
- per-masker normalization policy;
- synthesis exponent and aggregation semantics;
- supported level/frequency domain and validity mask;
- status/confidence/abstention result.

Do not force this into the current masking configuration until the interface semantics are agreed. Keep the current Schroeder candidates as fixed, level-independent baselines. Keep every new model diagnostic/shadow-only. No EQ, gain, headroom, bass, or production playback decision may depend on it.

## Gates before a production-capable model

1. Complete primary-source and experimental-domain audit for the selected candidate.
2. Define how a real, measured calibration profile supplies SPL or PEAQ-equivalent energy values; no nominal 92 dB SPL default.
3. Define exact Bark coordinate, band geometry and finite-band integration.
4. Define per-masker and per-target normalization.
5. Define the multi-masker synthesis domain and exponent.
6. Build an independent slow reference implementation and cross-check every coefficient/output against published equations.
7. Add synthetic invariance/property tests and adversarial cases for invalid calibration, unsupported levels/frequencies, partial bands and zero energy.
8. Benchmark bounded worker cost and memory; no callback work or locks.
9. Only after software/equation gates, conduct controlled listening/detection evaluation. Synthetic truth alone cannot establish human perceptual truth.

## References

- Bosi, M. and Goldberg, R. E. (2003). *Introduction to Digital Audio Coding and Standards*. Springer/Kluwer, Chapter 7, especially §4, pp. 183–185. DOI: 10.1007/978-1-4615-0327-9.
- Voran, S. (1995). “Observations on Auditory Excitation and Masking Patterns.” Proceedings of the 1995 IEEE Workshop on Applications of Signal Processing to Audio and Acoustics. NTIA/ITS.N3. https://its.ntia.gov/publications/download/waspaa95.pdf
- Kabal, P. (2003). *An Examination and Interpretation of ITU-R BS.1387: Perceptual Evaluation of Audio Quality*, version 2. McGill University, especially §§2.4–2.8 and Appendix B. https://www.mmsp.ece.mcgill.ca/Documents/Reports/2002/KabalR2002v2.pdf
- Zwicker, E. and Fastl, H. (1990). *Psychoacoustics: Facts and Models*. Springer. Cited by Bosi and Goldberg for the underlying masking/excitation measurements; exact dataset-to-coefficient derivation remains a follow-up source audit.


## Interface design follow-up

The proposed model-neutral worker-side contract is documented in [Psychoacoustic Spreading Interface Design](PSYCHOACOUSTIC_SPREADING_INTERFACE_DESIGN.md). It separates level-domain validation, single-masker spreading, multi-masker synthesis, and the masking-index/threshold stage. It is design-only; no runtime API or callback changes have been made.
