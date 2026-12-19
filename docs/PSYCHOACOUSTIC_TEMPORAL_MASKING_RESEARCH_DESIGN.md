# Temporal Masking Research Design

## Status and scope

Research design only. This document defines a testable, parameterized candidate for non-simultaneous auditory masking. It does not claim perceptual calibration, clinical validity, or production readiness. No runtime integration is authorized by this work.

The first implementation stage will be an offline, deterministic research evaluator operating on synthetic, band-limited masker/probe sequences. It will not run in the audio callback.

## Phenomena to keep separate

- **Forward masking (post-masking):** a masker ends before a later probe begins. The probe's effective threshold may remain elevated after the masker offset.
- **Backward masking (pre-masking):** a masker begins after a probe. Its influence on the preceding probe is generally much shorter and its mechanisms are less settled.
- **Simultaneous masking:** temporal overlap. This remains the responsibility of the existing static masking model; temporal tails must not double-count the overlapping interval.

Forward and backward masking must have independent parameters and kernels. Do not mirror one kernel around time zero or force a common time constant.

## Evidence and modeling constraints

Published psychoacoustic work reports that temporal masking depends on masker level, duration, spectrum, probe spectrum, and temporal separation. Forward masking commonly persists much longer than backward masking, but reported extents vary with experimental conditions and listeners. Forward-masking recovery is not adequately represented by one universal fixed duration. Experimental work also reports frequency-dependent recovery and effects of masker duration and level.

References used to motivate the design:

1. The PsyAcoustX methods paper provides reproducible forward/backward masking paradigms and reviews physiological and perceptual accounts: https://pmc.ncbi.nlm.nih.gov/articles/PMC4601020/
2. Modeling the additivity of nonsimultaneous masking (1995), reporting good fits from compressive nonlinearity followed by temporal integration: https://pubmed.ncbi.nlm.nih.gov/7852196/
3. The development and decline of forward masking (1988), documenting effects of signal frequency, masker duration, level and delay: https://pubmed.ncbi.nlm.nih.gov/3350775/
4. Adaptation and forward masking, describing adaptation and recovery time scales while emphasizing model and species dependence: https://academic.oup.com/book/7151/chapter-abstract/151711890

These sources support qualitative structure and experimental variables, not a ready-made universal parameter set for Psychic. Literature values must be traced to the exact stimulus paradigm before they are used as numeric defaults.

## Candidate representation

Use a per-auditory-band temporal state, with explicit sample-time or monotonic frame-time metadata:

- band energy: non-negative linear power in a declared domain.
- masker level: derived from band energy only after the domain and reference are known.
- masker duration: measured from the observed masker envelope, not guessed from a single frame.
- probe time: time at which probe energy is evaluated.
- gap: signed separation between masker offset and probe onset; negative/overlap cases belong to the simultaneous component until explicitly partitioned.
- forward state: accumulated post-masker state, independently decaying after masker offset.
- backward state: short pre-masker influence evaluated only for a probe that precedes a later masker.

A first candidate forward kernel may be a weighted sum of exponentials or a bounded log-delay lookup, with parameters exposed rather than hidden:

    F_b(t) = sum_k a[b,k] * exp(-t / tau[b,k]), for t >= 0.

This is a numerical hypothesis, not a claim that cochlear recovery is literally a sum of exponentials. Enforce non-negative finite coefficients and time constants. Keep the number of terms small and fixed.

A first candidate backward kernel may use a separately parameterized, finite-support pre-masking envelope:

    B_b(t) = g_b(-t) for -T_b <= t < 0, and zero outside that support.

Do not select T_b or the shape from generic textbook ranges alone. The support and shape must be explicit experimental sweep parameters.

The evaluator must not interpret these functions directly as audibility or detection probability. Initially they produce a candidate excess-masking contribution in a clearly declared linear-power or dB threshold domain. Conversion to a detection-threshold prediction requires perceptual data and a separately documented mapping.

## First forward-kernel prototype

The initial offline implementation is in `tests/psychoacoustic_forward_masking.h/.cpp`. It evaluates a fixed-capacity mixture of up to four exponential recovery terms:

    K(t) = sum_k w_k * exp(-t / tau_k).

The caller supplies non-negative weights whose sum cannot exceed one, positive time constants, a finite support limit, non-negative masker power, and a non-negative masker-to-probe gap. The output is a normalized kernel value and a contribution in the caller's same linear-power domain. Inputs beyond declared support return an explicit `outside_support` status with zero contribution.

The prototype now exposes an optional saturating duration-sensitivity term, defined as a convex blend between a duration-independent floor and `1 - exp(-duration / duration_time_constant)`, and accepts masker duration as an independent input. Its duration curve is a configurable candidate shape, not a fitted auditory law. Masker level now has an optional, independently disabled-by-default recovery hypothesis: above a positive reference power, effective exponential time constants are scaled by `1 + sensitivity * max(0, ln(masker_power / reference_power))`. This predicts slower recovery for stronger maskers, but it is only a bounded candidate shape; it is not calibrated and must be compared against alternative hypotheses and compatible perceptual evidence. With sensitivity zero, the original level-proportional model is preserved. Frequency spread, multiple-masker integration, and perceptual thresholds remain out of scope. It does not infer calibrated values. Its tests establish deterministic evaluation, finite/range validation, monotonic temporal decay, support handling, a saturating duration sweep, and proportional linear-power scaling when level modulation is disabled, monotonic increase of normalized recovery with level above the reference in the selected candidate, and zero-gap invariance. A factorial duration × level × gap grid additionally verifies the candidate's explicit separability: duration contributes a multiplicative gain while level changes the recovery shape, with no duration-dependent change to that level response. This is a structural property of the chosen formula, not evidence that real auditory masking is separable; duration–level interaction remains an open model-comparison question. These are software/model-shape checks, not psychoacoustic validation.


## Forward-masking level-response model comparison

Do not assume the current recovery-time hypothesis is the only plausible level law. Compare at least:

1. **Amplitude-only compression:** masker level changes contribution magnitude (for example, a power-law mapping), while normalized temporal recovery remains level-invariant.
2. **Recovery-time modulation:** masker level changes recovery time constants, as in the current logarithmic candidate. This changes normalized temporal shape away from zero gap.
3. **Mixture reweighting:** masker level changes the relative weights of fast and slow recovery components while their time constants remain fixed.

The test comparison now includes all three families. The mixture candidate uses two fixed time constants and a bounded, clipped log-level interpolation between low- and high-level slow-component weights; the fast weight is the remainder of a fixed total weight. This construction preserves the zero-gap sum while changing the normalized decay shape at nonzero gaps. Tests sweep several powers and delays, verify finite bounded output and the chosen monotonic direction, and contrast its parameter operation with recovery-time scaling. The direction and numeric sweep settings are deliberately illustrative, not a universal auditory law.

The comparison also computes a normalized late-tail/early-response ratio over the selected delay window. This compactly describes one aspect of curve shape and is explicitly window-dependent; it is not a perceptual metric. The synthetic test verifies that the selected recovery-time and mixture settings both change this ratio with level, while amplitude-only compression leaves it invariant, and that the two selected high-level candidates yield different ratios. Such separation is conditional on the chosen parameter values and delays: it does not establish that the families are globally identifiable, nor that real listeners follow any of them.

The tests also make structural ambiguity explicit. With level-recovery sensitivity set to zero, the recovery-time family reduces to the same normalized delay signature as amplitude-only compression. With a constant fast/slow mixture weight, the mixture family has no level-dependent signature to identify. A weak-sensitivity case is checked against a declared numerical comparison tolerance to demonstrate near-overlap. That tolerance is only a software diagnostic: it is not a psychophysical just-noticeable difference, a measurement-noise estimate, or a model-selection threshold.

These are equation-identifiability and software-shape checks only; they neither fit perceptual observations nor select a winning family. Distinct formulas may still be difficult to distinguish over a limited measured delay/level range. A real identifiability study must use measured repeatability/uncertainty and held-out stimulus conditions; when competing predictions differ by less than that uncertainty, the evaluator should preserve ambiguity rather than force a model label.

A deterministic finite-window fitting test now lets the two-component mixture family optimize its fast/slow time constants and low/high-level weights against synthetic recovery-time data. It fits only a training grid (three levels × four delays), then evaluates two unseen levels and two unseen delays. In this illustrative sweep, the fitted mixture reaches training RMSE below 0.01 and held-out RMSE below 0.01 in normalized-kernel units. This demonstrates that two structurally different parameterizations can approximate one another closely over a bounded observation window, even after the alternative family is allowed to fit its own parameters. The grid-search bounds and 0.01 tolerance are numerical test settings, not perceptual thresholds or evidence that real listeners cannot distinguish the models. A reverse-direction fit was added as well: synthetic data from a level-dependent mixture-reweighting family are fitted by a recovery-time family with a shared level-dependent time scale. The fit uses the same training/held-out split. The selected grid gives training RMSE below 0.01 and held-out RMSE below 0.01, with maximum held-out absolute error below 0.01 in normalized-kernel units. This makes the finite-window ambiguity bidirectional for these constructed examples; it does not establish general equivalence, nor a perceptual indistinguishability threshold. Both directions should be treated as counterexamples to overconfident model selection, not as evidence that the mechanisms are interchangeable in the auditory system.

The reverse-direction synthetic fit is now implemented: the recovery-time family fits mixture-reweighting data on the same training/held-out split. In the selected grid, the best fit is interior to the search bounds (fast tau 16 ms, slow tau 60 ms, fast weight 0.45, level sensitivity 0.225), with training RMSE 0.00501, held-out RMSE 0.00345, and maximum held-out absolute error 0.00615. These are normalized-kernel errors for the constructed example only. The two directional fits establish bounded numerical counterexamples to overconfident model selection, not universal equivalence or human perceptual indistinguishability.

Empirical selection requires compatible published or consented perceptual measurements, matched stimulus domains and masker/probe spectra, held-out conditions, residual analysis, and uncertainty estimates. Penalize unnecessary parameters and abstain outside the measured stimulus envelope. Until such evidence exists, leave level modulation disabled by default and retain the simpler baseline.

## Accumulation and nonlinearity

Evaluate at least two candidate accumulation orders offline:

1. Sum non-overlapping masker contributions in linear power, then apply a compressive mapping.
2. Apply a compressive mapping per masker, then sum the contributions.

The 1995 nonsimultaneous-masking modeling literature reports good fits using a compressive power-law stage followed by temporal integration. This motivates testing order 2; it does not establish it as universally correct for every stimulus or domain.

Never sum dB values as if they were linear power. Keep any dB-domain threshold offset separate from linear-power state.

## Required experimental matrix

Use deterministic, generated stimuli only; do not commit audio files.

### Forward masking
- Masker-to-probe gaps: dense near zero, then progressively wider through at least 200 ms.
- Multiple masker durations, including brief and sustained bursts; characterize a configurable saturating duration term without treating its shape as calibrated.
- Multiple masker levels with fixed probe level; compare the disabled baseline against candidate level-dependent recovery laws (including the current logarithmic time-constant scaling) without selecting a law absent supporting data.
- Same-band, adjacent-band, and separated-band probe conditions.
- Tone and noise maskers; tone and noise probes.
- Single masker and temporally separated masker trains.
- Probe phase variation for tonal cases where relevant.

### Backward masking
- Probe-to-masker gaps concentrated near zero and over a short pre-masking interval.
- Vary masker level, duration, and spectral relationship independently.
- Keep probe identical while changing only masker onset/delay.
- Include time-reversed stimulus pairs as a control, but do not assume time reversal makes the auditory mechanisms symmetric.

### Controls
- Probe alone.
- Masker alone.
- Simultaneous overlap routed only through the existing simultaneous model.
- Long-gap control expected to approach the unmasked baseline.
- Zero-energy and invalid-input cases.
- Two-masker additivity cases.

Record all input parameters, domain, status, predicted contribution, and intermediate state. No hidden default calibration.

## Acceptance criteria for the first evaluator

- Deterministic output for identical inputs.
- Independent forward and backward parameter sets.
- Correct sign and time ordering: a preceding masker affects a later probe through forward state; a following masker affects an earlier probe only through backward state.
- No temporal contribution outside declared support, within numerical tolerance.
- Monotonic decay with increasing gap for each individually configured non-negative kernel.
- Longer masker duration and higher level are measured as independent variables; no direction of effect is hard-coded until supported by a selected model and tests.
- Simultaneous overlap is not counted twice.
- Multiple maskers obey the selected accumulation order and are tested against an independent oracle.
- Invalid, non-finite, out-of-order, or unsupported timing metadata yields explicit status/abstention rather than a fabricated estimate.
- Fixed-capacity or caller-owned storage; bounded work; no allocation, lock, I/O, logging, FFT planning, or blocking in callback code. This stage remains offline/worker-side.

## Calibration and confidence

All numeric coefficients begin as uncalibrated research parameters. Preserve provenance per parameter: source, stimulus conditions, fitted range, uncertainty, and whether the value is literature-derived, measured, or merely a sweep setting. Do not collapse across bands or extrapolate outside measured conditions without marking the result unsupported.

The evaluator must distinguish:
- measured acoustic input,
- derived band energy,
- model-predicted excess masking,
- perceptual detection threshold (not available without human data).

No synthetic test can establish human detection thresholds. Future perceptual calibration requires a lawful, consented listening protocol and suitable reviewers or published datasets with compatible stimulus conditions.

## Deferred work

- No binaural interaction or spatial unmasking in this milestone.
- No fusion with tonality or harmonicity scores.
- No unified perceptual engine until forward and backward components have independent tests and bounded uncertainty.
- No production dependency, callback integration, or public API change without explicit approval.


## Forward-masking multi-masker accumulation experiment

The offline forward accumulator in `tests/psychoacoustic_forward_masking_accumulation.h/.cpp` mirrors the backward-path experiment while remaining independently typed and tested. It evaluates the same two candidate orders with fixed capacity eight, a positive reference power, and a compressive exponent in (0, 1]. The forward temporal kernel supplies contributions for several masker-to-probe gaps; a masker outside the configured forward support is excluded rather than silently treated as an active contribution.

Tests compare both orders against independently written scalar oracles, verify that the nonlinear example distinguishes the orders, confirm exponent-one identity, permutation invariance, zero handling, invalid-input rejection, and explicit overflow failure. This validates bounded forward-path arithmetic and timing integration only. It does not demonstrate real multi-masker additivity or choose a universal accumulation law.

## First backward-masking kernel prototype

The independent offline implementation is in `tests/psychoacoustic_backward_masking.h/.cpp`. Its input interval is explicitly the non-negative time from probe offset to the later masker onset; negative intervals and simultaneous overlap are not accepted by this component and remain routed to the simultaneous-masking path. It evaluates a fixed-capacity mixture of up to four independently configured exponential terms over a caller-declared finite support. The coefficients and time constants are independent of the forward kernel, and no symmetry or shared decay parameter is imposed.

The first tests cover zero-gap gain, monotonic decay over the configured interval, exact support-boundary inclusion, outside-support abstention, zero masker energy, malformed/non-finite parameters, deterministic repeatability, and independent parameter mutation. This establishes a bounded software candidate and timing contract only. It does not select a backward-masking time range or shape from listener data, imply a universal pre-masking duration, or predict audibility. The short support in the test is an illustrative sweep bound, not a calibrated perceptual limit.


## Backward-masking multi-masker accumulation experiment

The offline accumulator in `tests/psychoacoustic_backward_masking_accumulation.h/.cpp` compares two explicitly different candidate orders using a fixed capacity of eight masker contributions:

1. Sum contributions in linear power, then apply a reference-normalized compressive power law.
2. Apply the same compressive mapping to each contribution, then sum in linear power.

The exponent is constrained to (0, 1], and exponent 1 is the linear identity for both orders. The reference power and all contributions must share the same caller-declared linear-power domain. The implementation never adds dB values. It uses log-domain evaluation for the compressive mapping and explicitly rejects overflow rather than clipping.

The test builds several independent backward-masker contributions from the temporal kernel, excludes a masker outside the temporal support, and compares each accumulation order against a separately written scalar oracle. It also checks that the two orders differ for a selected nonlinear example, converge to linear addition at exponent one, remain permutation invariant, handle zero contributions, reject malformed inputs, and report overflow. This is a numerical implementation comparison only. It does not select the biologically correct order, establish cross-masker additivity, model frequency interactions, or calibrate the compression exponent. The next model-selection step requires measured or literature-matched data and should retain both candidates if evidence cannot distinguish them.



## Temporal interval routing contract

The research-only interval classifier in `tests/psychoacoustic_temporal_routing.h/.cpp` accepts absolute masker and probe intervals and routes them before either nonsimultaneous kernel is called. Intervals are finite, strictly positive-duration, and interpreted as half-open `[onset, offset)` ranges. If the masker ends at or before probe onset, the relation is forward masking and the gap is probe onset minus masker offset. If the probe ends at or before masker onset, the relation is backward masking and the gap is masker onset minus probe offset. A positive-duration intersection is simultaneous masking and is routed away from both temporal kernels.

Exact endpoint contact is deliberately classified as nonsimultaneous with a zero gap, consistent with half-open intervals; it is not a positive-duration overlap. Invalid, zero-duration, reversed, or non-finite intervals return `invalid_interval`. The classifier does not estimate masking, decide support limits, infer event boundaries, or resolve timestamp uncertainty. Callers must supply trustworthy interval boundaries and route simultaneous cases only to the simultaneous model. This prevents one event pair from entering both temporal directions, but does not by itself establish perceptual additivity.


## Temporal boundary uncertainty routing

The companion classifier in `tests/psychoacoustic_temporal_boundary_uncertainty.h/.cpp` accepts nominal onset/offset timestamps plus independent, symmetric absolute uncertainty bounds for each boundary. It constructs conservative earliest/latest boundary limits and routes to forward or backward masking only when the entire admissible timing envelope preserves that ordering. The returned gap is an interval with minimum and maximum possible values, not a point estimate.

Simultaneous masking is returned only when positive-duration overlap is guaranteed for every admissible boundary realization. If a nominal separation can become overlap, a nominal overlap can disappear, or the uncertainty envelope can collapse/reverse an event, the result is `ambiguous`; malformed or non-finite inputs are `invalid_input`. Ambiguous results must not be forced into either temporal kernel. The caller may improve event-boundary estimates or route to a separately defined uncertainty-aware path.

The uncertainty values are supplied by the event detector or measurement pipeline. This classifier does not estimate them, assume a statistical distribution, or convert them into confidence probabilities. Its guarantees are deterministic bounds only. The tests exercise forward/backward gap bounds, guaranteed overlap, boundary-crossing ambiguity, event-collapse ambiguity, and invalid uncertainty. This is a conservative routing contract, not perceptual validation.

## Propagating timing uncertainty through the forward kernel

`psychoacoustic_forward_masking_bounds.h/.cpp` propagates a guaranteed forward-gap interval into a deterministic interval for normalized kernel value and excess masking power. Because the current forward kernel is monotone non-increasing in gap for its validated non-negative terms, the maximum contribution is evaluated at the minimum admissible gap and the minimum contribution at the maximum admissible gap. If the gap interval crosses the configured finite-support boundary, the lower contribution bound is zero; if the entire interval lies beyond support, the result is `outside_support`.

This operation accepts only a `forward` timing relation. Ambiguous timing returns `ambiguous_timing`; backward or simultaneous timing is not silently reinterpreted as forward. It does not assign probabilities, confidence scores, or a best-guess timestamp. Tests compare both interval endpoints against independent calls to the point estimator, and cover support crossing, fully out-of-support intervals, ambiguous and wrong-direction relations, and malformed bounds. This remains a deterministic software contract, not evidence that the underlying kernel is perceptually calibrated.

## Propagating timing uncertainty through the backward kernel

`psychoacoustic_backward_masking_bounds.h/.cpp` propagates a guaranteed backward-gap interval into deterministic bounds for normalized kernel value and excess masking power. The backward kernel is monotone non-increasing in the non-negative probe-to-masker gap for validated non-negative terms, so the maximum contribution is evaluated at the minimum admissible gap and the minimum contribution at the maximum admissible gap. If the interval crosses the configured finite-support boundary, the lower bound is zero; if its entire range is beyond support, the result is `outside_support`.

The operation accepts only a `backward` timing relation. Ambiguous timing returns `ambiguous_timing`; forward and simultaneous relations are not reinterpreted. Tests compare both endpoints against the point estimator and cover support crossing, fully out-of-support intervals, ambiguous and wrong-direction relations, malformed bounds, invalid masker power, and invalid configuration. The bounds are deterministic software outputs, not probabilities, confidence scores, or perceptual calibration.

## Unified uncertainty-aware temporal dispatch

`psychoacoustic_temporal_masking_evaluator.h/.cpp` provides a single dispatcher over the already independent forward and backward masking kernels and their deterministic uncertainty bounds. It routes a guaranteed forward relation only to the forward estimator, a guaranteed backward relation only to the backward estimator, and never evaluates both temporal kernels for one event pair. Guaranteed simultaneous overlap is explicitly returned as `simultaneous_requires_static_model`; the static simultaneous masking model remains a separate path and is not reimplemented or accumulated here. Ambiguous timing remains unresolved, and malformed timing or energy is rejected.

The evaluator is an orchestration boundary, not a unified perceptual law: it does not combine temporal contributions across event pairs, select psychoacoustic coefficients, infer probabilities, or claim calibrated audibility. Tests verify mutually exclusive routing, untouched non-selected outputs, simultaneous handoff, ambiguity, invalid input, and finite-support handling. This remains offline/worker-side research code, not callback or production integration.



## Multi-masker accumulation with timing uncertainty

The forward and backward accumulation components now accept fixed-capacity arrays of per-masker excess-power intervals rather than requiring point contributions. Each interval must be finite, non-negative, and ordered. The typed forward and backward APIs remain separate so contributions from opposite temporal directions cannot be mixed accidentally. Callers must first resolve each event pair through the corresponding timing router and bounds estimator; only guaranteed-forward intervals enter the forward accumulator and only guaranteed-backward intervals enter the backward accumulator. Ambiguous pairs are unresolved inputs, not zero-valued maskers. Guaranteed simultaneous pairs remain on the static masking path and are not included in either temporal accumulator.

For both candidate orders, the compression mapping is monotone for the validated exponent range. Therefore the lower aggregate is computed from all lower endpoints and the upper aggregate from all upper endpoints: compress the endpoint sums for sum-then-compress, or compress each endpoint and sum for compress-then-sum. This produces a conservative enclosure for every combination of values within the supplied intervals. It makes no independence assumption and assigns no probabilities; shared timing uncertainty may make the enclosure wider than the physically attainable set. The output is a numerical bound on the selected candidate accumulation formula, not a perceptual confidence interval or an endorsement of either accumulation law.

Tests compare both endpoints against independent scalar oracles, enumerate endpoint combinations to verify containment, reject malformed/reversed intervals, and check overflow handling. Both directional paths remain offline/worker-side research code with fixed capacity eight; no callback or production integration is introduced.



## Fixed-capacity multi-pair batch orchestration

A batch evaluator now routes up to eight masker/probe pairs through the single-pair uncertainty-aware dispatcher and collects guaranteed-forward and guaranteed-backward contribution intervals into their respective typed accumulators. Outside-support pairs are counted as accounted zero temporal contributions. Ambiguous pairs are counted as unresolved and are never inserted as zeros. Guaranteed simultaneous pairs are counted as requiring the separate static masking model and are never inserted into either temporal accumulator. The result reports per-category counts, directional aggregate bounds, and an explicit temporal-coverage flag. If any ambiguous or simultaneous pairs exist, the result is marked partial or static-required rather than complete.

This is orchestration only: it does not merge forward and backward totals, resolve simultaneous masking, or infer missing contributions. The batch capacity is fixed at eight and the code remains offline/worker-side research code. An aggregate with incomplete temporal coverage must not be treated as a complete masking estimate.


The batch evaluator publishes results transactionally: if any pair or aggregate operation fails, it returns an error status with category counts and aggregate outputs reset, so callers cannot mistake a successfully processed prefix for a complete batch. Tests cover mixed directions, simultaneous-only routing, exact eight-pair capacity, and failure after an earlier valid pair. This is an output-consistency guarantee, not a claim of perceptual completeness.


## End-to-end batch permutation and accumulation-order checks

The temporal batch tests now permute the same eight forward pairs and the same eight backward pairs by reversing their input order, then compare the resulting lower and upper aggregate bounds for both candidate accumulation laws. Comparisons use a tight relative/absolute floating-point tolerance rather than requiring bitwise identity, because finite-precision addition is order-sensitive. The test also uses nonlinear exponents and verifies that sum-then-compress and compress-then-sum remain observably distinct for the selected synthetic batches. This exercises routing, kernel evaluation, uncertainty intervals, and aggregation together.

These checks establish numerical order stability within the declared tolerance for these bounded examples. They do not prove exact permutation invariance for all floating-point inputs, select either accumulation law, or establish psychoacoustic additivity. The two laws remain separate candidates pending compatible measured evidence.


## Independent temporal-kernel oracle stress sweep

The test-only psychoacoustic_temporal_masking_oracle_tests target evaluates forward and backward timing intervals through the complete single-pair dispatcher and batch accumulator, then compares the published aggregate bounds against independently written scalar expressions for each kernel. The oracle does not call the production point estimators, bounds functions, or accumulation helpers.

The sweep covers zero-width and nonzero uncertainty intervals, short and long gaps, intervals ending exactly at finite support, intervals crossing support, and intervals wholly outside support. For each in-support interval, 33 evenly spaced interior timing samples are evaluated by the scalar oracle and checked against the returned aggregate enclosure. The forward sweep also exercises duration saturation and level-dependent recovery together; the backward sweep uses its independent multi-exponential kernel. A unit-exponent, unit-reference single-contribution accumulation makes the batch aggregate directly comparable to the independent kernel result.

These checks validate the numerical enclosure and support-routing contract for the selected parameter fixtures. They do not validate the kernel shapes or coefficients against listeners, establish a perceptual threshold, or choose either multi-masker accumulation law. The oracle shares the mathematical candidate specification but not the implementation path, reducing the risk of a test that merely repeats a production helper's result.
