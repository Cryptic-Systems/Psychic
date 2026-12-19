# Binaural Masking Research Design

## Status and scope

Research design only. This document defines a staged, offline, deterministic research evaluator for binaural masking and binaural release from masking. It does not claim perceptual calibration, listener-independent localization accuracy, or production readiness. No audio-callback integration is authorized by this work.

The intended capability is to characterize how the relationship between the left- and right-ear signals changes masking estimates in controlled acoustic scenes. The first implementation must use paired synthetic ear signals and explicit stimulus ground truth. It must not infer a person's identity, track people, or produce weapon- or engagement-related outputs.

Keep three concepts distinct:

- **Binaural masking/unmasking:** how interaural differences between a signal and masker can change detectability relative to a defined diotic or monaural reference.
- **Binaural spatial cues:** measurements such as interaural time difference (ITD), interaural level difference (ILD/IID), and interaural coherence. These are acoustic descriptors, not calibrated source bearings.
- **Monaural masking:** the existing per-ear/within-ear masking estimates. Binaural processing must not silently replace or double-count them.

The first milestone is a research feature extractor and controlled model comparison, not a complete auditory scene analyzer.

## Evidence and modeling constraints

Binaural masking-level differences (BMLDs) depend on the interaural relationship of both the signal and the masker. Classic antiphasic-versus-diotic tone-in-noise conditions can produce substantial release, especially at low frequencies; this is not a universal gain that can be applied to arbitrary broadband sounds. Frequency, masker and signal duration, masker statistics, interaural delay, level differences, and stimulus configuration all matter.

The equalization-cancellation (EC) model is an established explanatory family: it attempts to equalize the masker representations across ears and cancel them, with internal errors/noise. It is a candidate model, not ground truth. Interaural cross-correlation and energy-difference models are useful descriptors or alternative decision variables, but simple normalized cross-correlation alone does not explain every binaural detection pattern. A model comparison is required rather than promoting one cue to a universal perceptual score.

Sources motivating this design:

1. Durlach (1963), *Equalization and Cancellation Theory of Binaural Masking-Level Differences*, JASA. https://daviddurlach.com/nat/wp-content/uploads/2016/10/Durlach_JASA_1963_ECModel.pdf
2. Gilbert et al. (2015), *The Neural Substrate for Binaural Masking Level Differences in the Auditory Cortex*, Journal of Neuroscience. https://pmc.ncbi.nlm.nih.gov/articles/PMC4287143/
3. *Binaural detection with narrowband and wideband reproducible noise maskers. IV. Models using interaural time, level, and envelope differences*, JASA. https://pmc.ncbi.nlm.nih.gov/articles/PMC3985905/
4. Kohlrausch (1986), *The influence of signal duration, signal frequency and masker duration on binaural masking level differences*, Hearing Research. https://pubmed.ncbi.nlm.nih.gov/3745025/
5. Albeck, Nebenzahl & Lewis (1992), *Temporal structure model of binaural masking level difference*, JASA. https://pubmed.ncbi.nlm.nih.gov/1401525/
6. Breebaart, van de Par & Kohlrausch (1999), *The contribution of static and dynamically varying ITDs and IIDs to binaural detection*, JASA. https://pubmed.ncbi.nlm.nih.gov/10462803/

These references motivate variables and competing hypotheses. They do not provide a universal coefficient set for Psychic. Any numeric parameter must be tied to a specific stimulus paradigm and source; otherwise it remains an explicitly synthetic test setting.

## Input contract

Each observation is a synchronized pair of left/right signals or equivalent paired per-band complex/analytic representations, with:

- sample rate and common time origin;
- explicit channel mapping and polarity convention;
- identical analysis windows and latency for both channels;
- per-ear band energy in a declared linear-power domain;
- validity/quality flags for clipping, silence, missing samples, and channel mismatch;
- optional known synthetic target and masker components for oracle evaluation.

Do not infer channel synchronization from array length alone. A relative channel delay may be a real acoustic cue, a device-chain artifact, or a clock/synchronization error. The evaluator must expose calibration and synchronization uncertainty instead of treating every measured delay as scene geometry.

For the first implementation, use deterministic generated stimuli: diotic signals, antiphasic signals, controlled ITDs, controlled ILDs, independent and correlated maskers, narrowband and broadband noise, tone-in-noise, and combinations with known target/masker decomposition. Do not commit raw audio or generated corpus files.

## Feature layer: measurements before interpretation

Compute per-band descriptors with explicit units and validity:

- **Interaural level difference:** a documented dB difference derived from paired band powers with a floor/near-silence policy. If either ear is below the valid floor, return an invalid/low-energy status rather than an unbounded ratio.
- **Interaural time/phase difference:** estimate only within frequency regions and signal conditions where the estimator is meaningful. Use bounded lag search and a documented sign convention. Preserve ambiguity for periodic or multi-peaked correlation functions.
- **Interaural coherence/correlation:** report the estimator, window, normalization, and confidence/validity conditions. Do not equate a high correlation peak with a unique source or a calibrated perceptual image.
- **Interaural envelope differences:** retain as a separate feature from fine-structure phase/time cues, especially where carrier phase is unreliable.
- **Per-ear energy and monaural masking context:** retain both ear-specific values; do not discard the better-ear information.

Feature outputs must distinguish a measured value from an inferred quantity. No feature alone should be named a direction, bearing, or source location.

## Candidate binaural masking models

Implement competing candidates behind a common, typed interface. Keep per-frequency-band results and a declared reference condition.

1. **Monaural/better-ear baseline.** Compute the left and right monaural estimates independently and retain the better-ear result as a baseline. This is an essential control; binaural release must not be credited for an improvement already explained by one ear having a better signal-to-masker ratio.
2. **Interaural cue statistics.** Derive signal-versus-masker differences in ITD/phase, ILD, envelope, and coherence where synthetic ground truth permits. These are explanatory features, not direct dB release estimates.
3. **Equalization-cancellation candidate.** Fit a bounded delay and gain to align masker components between ears, subtract the equalized representations, and quantify residual masker energy alongside retained target energy. Include explicit internal-delay/gain mismatch or noise parameters. Bound search, normalization, and output. Do not assume perfect cancellation or allow a near-zero residual denominator to create unbounded release.
4. **Cross-correlation candidate.** Use normalized cross-correlation or related temporal-structure statistics as a distinct candidate. Retain peak height, peak lag, peak ambiguity, and window dependence. Do not treat this candidate as interchangeable with EC.
5. **Cue-combination candidate.** Only after the independent baselines are validated, compare a bounded combination of fine-structure ITD, envelope ITD, ILD, and better-ear information. Keep coefficients explicit and independently configurable; no fitted weights are to be invented from synthetic labels.

The initial output should be a bounded *candidate binaural masking-release descriptor relative to the declared reference*, plus diagnostics and abstention status. It must not be presented as an audibility probability or a universal dB benefit until matched perceptual data supports that interpretation.

## Required controls and test matrix

Every model candidate must be tested against controls that isolate its assumptions:

- identical left/right target and masker (diotic reference);
- target polarity inversion with diotic masker and the converse masker inversion;
- controlled ITD with zero ILD, controlled ILD with zero ITD, and reinforcing/opposing ITD–ILD combinations;
- common delay applied to both ears (should not create an interaural cue);
- common gain applied to both ears (should not create an ILD);
- channel swap (cue signs must reverse consistently);
- polarity inversion of both channels (interaural relations should remain unchanged);
- controlled sample-rate mismatch, fractional delay, and channel skew as invalidation/uncertainty tests;
- low-frequency narrowband, higher-frequency narrowband, broadband, and envelope-modulated stimuli;
- correlated, partially correlated, and independent masker pairs;
- target and masker duration sweeps;
- silence, near-silence, clipping, NaN/Inf, malformed buffer lengths, and insufficient-window cases.

Test low-frequency fine-structure cues separately from high-frequency envelope/level cues. Do not impose a hard universal frequency boundary without a documented filterbank and experiment. Use sweeps around transitions and report the filter bandwidth and center frequency.

## Numerical and behavioral invariants

- Identical common-mode operations on both channels must not fabricate an interaural difference.
- Swapping ears must reverse signed ITD/ILD conventions while preserving unsigned magnitudes and validity.
- A common polarity inversion must preserve interaural relationships; a one-ear inversion must change the expected phase relation.
- ITD estimates must remain within configured lag bounds; ambiguous periodic peaks must remain ambiguous.
- ILD must remain finite and bounded under the documented low-energy policy.
- Coherence/correlation must remain in its mathematical range within tolerance and explicitly flag degenerate energy.
- EC search and cancellation must be bounded, deterministic, and robust to near-singular cases.
- No candidate may claim a binaural benefit when its target and masker have identical interaural relations under the tested idealized conditions, unless its own documented assumptions explain the deviation.
- The better-ear baseline must be reported beside any binaural candidate.
- Invalid channel alignment, insufficient data, or unresolved cue ambiguity must result in an explicit invalid/partial/ambiguous status, not a fabricated zero cue or confident estimate.
- Repeated identical input/configuration must produce identical output.
- All accumulations must use declared units and numerically stable bounded operations.

## Model evaluation and acceptance

The first acceptance stage is software correctness on synthetic stimuli, not listener validation:

1. Independent scalar reference calculations for ITD/ILD/coherence on small deterministic fixtures.
2. Channel-swap, common-mode, polarity, and delay metamorphic tests.
3. Grid sweeps across frequency, ITD, ILD, masker correlation, and target/masker duration.
4. EC versus cross-correlation versus better-ear comparisons on held-out synthetic conditions.
5. Explicit adversarial fixtures: periodic ambiguity, broadband transient, decorrelated noise, silence, clipping, and channel skew.
6. Fixed-size inputs/outputs where practical; no dynamic allocation or unbounded search in the analysis path.
7. Documented error envelopes, support, and abstention behavior.

Synthetic success establishes implementation consistency only. It does not validate perceptual accuracy. Later validation requires compatible published datasets or ethically collected listener data with stimulus metadata, calibration, repeated trials, and held-out conditions. Until then, keep model families separate and report disagreement/uncertainty rather than selecting a winner.

## Integration boundary

All initial binaural work remains offline/worker-side research code. No audio callback integration, production dependency, shared platform change, or automatic spatial tracking is part of this milestone. If a later runtime path is proposed, separately review bounded execution cost, channel synchronization, lock-free publication, memory lifetime, and graceful abstention under degraded input.

## Milestone sequence

1. Paired-channel input contract and deterministic synthetic fixture generator.
2. Independent ITD, ILD, interaural coherence, and envelope-difference estimators with scalar oracles.
3. Metamorphic invariants: channel swap, common-mode transforms, polarity, and delay.
4. Better-ear baseline and controlled BMLD stimulus matrix.
5. Bounded EC candidate with explicit mismatch/internal-noise parameters.
6. Independent cross-correlation/temporal-structure candidate.
7. Comparative uncertainty and held-out synthetic evaluation.
8. Research acceptance review; only then consider the next perceptual-engine milestone.


## Temporal-correlation contrast descriptor (research-only)

A target-versus-masker temporal comparison may be reported as a separate
comparison axis alongside the better-ear baseline and EC candidate. It
estimates the bounded interaural cross-correlation ITD primitive independently
for the explicitly supplied target pair and masker pair, then reports:

- each component's signed peak lag, peak correlation, and validity/ambiguity;
- signed and absolute separation between the two estimated lags;
- target-minus-masker difference in absolute peak-correlation magnitude.

This is a **comparison descriptor**, not a new independent correlation
algorithm: it reuses the same ITD primitive as the low-level cue estimator.
It is not a masking-level difference, dB release, audibility probability, or
source bearing. A valid result requires compatible frame windows, sample
rates, interaural timing metadata, and matching absolute analysis-window
start times across target and masker. Matching only the left-to-right skew
within each pair is insufficient: both components must refer to the same
analysis interval. If either component is low-energy,
periodically ambiguous, invalid, or misaligned, the comparison abstains and
retains the component-level status. Synthetic tests can verify sign, symmetry,
common-gain behavior, and failure handling, but cannot establish perceptual
validity.
