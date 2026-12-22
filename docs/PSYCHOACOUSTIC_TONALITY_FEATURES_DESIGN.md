# Psychoacoustic Tonality Features — Research Design

Status: implementation plan for a diagnostic feature extractor. No masking-strength law or production decision is approved.

## Why this milestone exists

Masking strength depends on masker character, not only total energy. Psychoacoustic literature reports that narrow-band noise can mask a probe more strongly than a tone of comparable energy near its centre frequency. Multi-tone relationships and harmonic structure can also matter: equal-power multi-tonal maskers with different harmonic/inharmonic structure need not produce the same masking pattern.

The existing Psychic masking engine accepts per-source masker-strength adjustments, but deliberately does not infer them. This milestone must not turn a heuristic tonality score into an unvalidated masking gain.

## Research sources and what they support

1. **Taghipour et al., AES Convention 134 (2013), “Partial Spectral Flatness Measure for Tonality Estimation in a Filter Bank-Based Psychoacoustic Model for Perceptual Audio Coding,” Paper 8824.** The paper studies partial spectral flatness in a filter-bank model and compares it with prediction-based tonality estimation using subjective audio-coding preference tests. It motivates resolution-aware, band-local tonality rather than a single global frame label. https://aes.org/publications/elibrary/elibrary-page/?id=16725
2. **Taghipour et al., EUSIPCO (2014), “A Psychoacoustic Model with Partial Spectral Flatness Measure for Tonality Estimation.”** It describes partial SFM and notes that tonal and noise-like maskers have different masking strength; it also discusses difficulty around rapid transitions between tonal and transient-like segments. https://www.eurasip.org/Proceedings/Eusipco/Eusipco2014/HTML/papers/1569918015.pdf
3. **Najaf-Zadeh, Lahdili & Thibault, AES Convention 113 (2002), “Incorporation of Inharmonicity Effects into Auditory Masking Models,” Paper 5685.** The abstract reports that equal-power multi-tonal maskers with harmonic structure can produce lower masking thresholds than inharmonic multi-tonal maskers, motivating a later harmonic-relationship feature rather than treating all peaks as equivalent. https://aes.org/publications/elibrary/elibrary-page/?id=11281
4. **Chen, Taghipour & Edler (2014), “Comparison of two tonality estimation methods used in a psychoacoustic model,” DOI 10.1109/ICALIP.2014.7009886.** Supports comparing distinct estimators rather than assuming one tonality detector is definitive. https://doi.org/10.1109/ICALIP.2014.7009886

These sources motivate feature families. They do not establish one universally correct tonality-to-masking-strength conversion for Psychic.

## Design decision: estimate evidence, not a binary label

The first implementation should return per-band diagnostic features and validity metadata. It must not output a hard tonal/noise classification as ground truth and must not modify the masking threshold.

For each supported Bark band, expose:

- **Partial spectral flatness (PSFM/SFM):** geometric-to-arithmetic mean ratio over a declared set of in-band spectral-density samples. Compute in the log domain with a documented numerical floor. A value near one indicates flatter/noise-like spectral energy; a lower value indicates more concentrated energy. This is a descriptor, not a perceptual label.
- **Peak prominence:** strongest local spectral peak relative to a robust local-neighbourhood reference, with peak-bin and neighbourhood geometry recorded. Do not hard-code a universal 7 dB decision boundary as a truth label.
- **Concentration:** fraction of band energy represented by a bounded set of local peaks. The peak-selection and neighbourhood rules must be explicit and deterministic.
- **Spectral support:** number of valid bins, effective bandwidth, frequency resolution, and partial-band support. Insufficient resolution returns not_observable rather than a fabricated score.
- **Optional harmonic-structure evidence (later sub-milestone):** harmonic-comb fit with a candidate fundamental, residual energy, and confidence. A harmonicity score must be distinguished from generic peakiness; inharmonic multi-tonal signals can be highly peak-like.
- **Optional across-frame persistence (later sub-milestone):** frequency/phase/amplitude predictability over a declared history. Keep this separate from temporal masking; it is evidence about signal structure, not a forward/backward masking model.

All features are per band and continuous. Preserve a status per feature: valid, insufficient_resolution, insufficient_bins, silence_or_below_floor, invalid_input, numerical_failure, or not_observable. Do not replace invalid values with zero.

## Input contract

The proposed first extractor consumes a worker-side one-sided power spectral density (PSD) representation with:

- FFT size, sample rate, window identity/normalization and hop size;
- exact one-sided bin frequency geometry;
- PSD units and normalization declaration;
- Bark mapping identity and per-band frequency edges;
- valid-band mask and partial-Nyquist support;
- finite, non-negative spectral values.

Do not infer PSD from integrated Bark-band power alone: integrated band energy loses the within-band distribution needed for spectral flatness and peak detection. The existing fractional Bark energy aggregator remains useful for energy features, but tonality needs the original resolved spectrum or a filter-bank representation with known passbands.

The initial implementation should use the current Zwicker Bark mapping only as an explicitly named Psychic research grid. The feature result must carry mapping and FFT metadata so later models cannot confuse it with PEAQ's distinct Bark scale.

## Numerical and algorithmic safeguards

- Use log-sum accumulation for geometric means; define a finite floor from the declared PSD scale and record when it is active.
- Treat exact silence and below-floor bands as unavailable/low-evidence, not maximally tonal.
- Exclude DC where the estimator's definition requires it; handle Nyquist and partial bands explicitly.
- Make neighbourhood widths depend on declared frequency/Bark geometry, not an unexplained fixed number of FFT bins.
- Require enough independent spectral samples for a meaningful flatness estimate; otherwise abstain.
- Peak detection must define plateau handling, ties, band-edge handling, and neighbour exclusion deterministically.
- Do not interpret FFT-bin count as independent perceptual resolution; window main-lobe width and leakage affect peak evidence.
- Validate scale invariance where mathematically expected, and test window/FFT-size sensitivity separately.
- Bound work by configured maximum FFT size and fixed band/bin capacities. All allocations and setup occur before processing; this is worker-side research code, not callback code.
- Never claim real-time safety based on fixed arrays alone.

## Synthetic validation corpus

Generate deterministic procedural signals only; do not commit raw audio.

1. Single sinusoid at bin-centred and off-bin frequencies, swept across Bark bands.
2. Two and many tones with controlled spacing, level ratios and phase.
3. Harmonic and inharmonic tone complexes with matched total energy.
4. Narrow-band Gaussian noise and broadband noise with matched band energy.
5. Tone embedded in narrow-band noise with controlled notch width.
6. Tone-plus-noise mixtures with continuous SNR sweeps.
7. Chirps and frequency-modulated tones to expose peak-detector brittleness.
8. Amplitude-modulated tones/noise to identify estimator sensitivity to window and hop.
9. Transient clicks and short bursts to expose leakage and insufficient temporal support.
10. Silence, near-floor signals, partial-Nyquist bands, invalid and adversarial numerical inputs.

Synthetic truth records component frequencies, amplitudes, phase, bandwidth and construction class. It must not be labelled as human perceptual ground truth.

## Independent tests and acceptance gates

1. Independent scalar SFM oracle with hand-computable vectors (flat spectrum, one dominant bin, zeros/floor cases).
2. Peak prominence oracle for isolated peaks, equal-height peaks, plateaus, boundary peaks and ties.
3. Harmonic/inharmonic matched-energy fixtures; verify features distinguish construction without claiming perceptual superiority.
4. Noise/tone matched-energy fixtures; verify descriptors behave consistently with their mathematical definitions.
5. Frequency, FFT-size, window and hop sweeps; document where outputs are resolution-dependent.
6. Scale invariance tests for SFM and normalized concentration; peak prominence in dB should be invariant to uniform gain away from floor/overflow.
7. Invalid/partial input, NaN, infinity, overflow, silence and below-floor abstention tests.
8. Determinism across supported compilers and platforms within declared tolerances.
9. Worker timing and allocation instrumentation on supported target hardware; separate from correctness CI.
10. Only after software/equation gates, compare against published perceptual datasets or conduct controlled listening/detection experiments.

## Integration boundary

- Initial extractor is diagnostic-only and separate from `compute_bark_masking_threshold`.
- No automatic population of `masker_strength_db`.
- No production EQ, gain, headroom, playback or spatial correction may depend on these features.
- Publish feature age, source frame identity, validity, estimator version and confidence/abstention.
- Later, a separately versioned model adapter may map validated tonality evidence to masker behavior. That adapter needs its own source audit, independent oracle, domain limits and perceptual validation.
- Keep the future temporal and binaural modules separate. Temporal persistence is not temporal masking; inter-channel differences are not binaural masking by themselves.

## Time-domain window/leakage counterfactual — 2026-12-22

A deterministic test-side radix-2 FFT fixture now renders a 1 kHz-region sinusoid directly in the time domain and compares rectangular and Hann windows at 4096, 8192 and 16384 samples (48 kHz). It evaluates both the nearest exact FFT-bin frequency for each size and a fixed 1000.37 Hz off-bin tone. The test computes the one-sided magnitude-squared spectrum and feeds it to the existing extractor; no audio corpus is committed.

The off-bin rectangular-window prominence varied by more than 4 dB across the tested FFT sizes, and the Hann-window result varied by more than 1 dB. At the shortest FFT, rectangular versus Hann off-bin prominence differed by more than 1 dB. These are test acceptance bounds for reproducing the observed sensitivity, not acceptable production tolerances. Exact-bin rectangular tones also produce extremely high prominence because the neighbouring bins approach the numerical floor; this illustrates why a floor-limited local ratio must not be interpreted as a calibrated perceptual tonality score.

Interpretation:
- FFT-grid position and window main-lobe/leakage materially affect the current fixed-two-bin prominence.
- A frequency-aware neighbourhood alone may not remove window dependence; the estimator must account for the declared window response or use a window-normalized/local spectral reference.
- The current PSD view does not carry window identity or normalization, so it cannot correctly compensate for window response. Do not add compensation until the upstream PSD contract and window metadata are identified.
- No estimator change, production promotion, masking-strength change, or perceptual claim is justified by this counterfactual.

Next: identify the canonical production PSD/window metadata path, then compare fixed-Hz, Bark-scaled and window-main-lobe-aware neighbourhood definitions on the same fixtures. Add two-tone spacing and matched-energy tone/noise tests before choosing a replacement.

## Proposed implementation sequence

1. Add a PSD/FFT geometry contract and independent test fixtures if the existing spectral representation does not already provide one.
2. Implement per-band partial SFM and support metadata.
3. Implement local peak prominence and energy concentration as separate features.
4. Add harmonic-structure analysis only after the simpler features are validated.
5. Compare feature estimators and document resolution/transition failure modes.
6. Keep all outputs shadow-only until perceptual evidence supports a separate masker-strength model.

## Implementation audit — 2026-12-22

The current test-side extractor is still diagnostic-only and is not ready for production promotion.

Verified implementation facts:
- The PSD view currently carries sample rate, FFT size and bin count, but not window identity/normalization, hop size, PSD normalization identity, or a Bark-map version/hash. This is narrower than the input contract above. Callers must not assume those missing fields are inferable.
- Peak prominence currently uses a configurable fixed radius in FFT bins (default two), clipped to the current Bark band. Its physical neighbourhood width therefore changes with FFT size and sample rate. This conflicts with the frequency/Bark-geometry requirement above and makes comparisons across FFT configurations unsafe until characterized.
- The extractor validates finite non-negative PSD values and resets output on invalid input. Finite values can nevertheless overflow the accumulated arithmetic mean; a regression test now asserts that this path fails closed and clears all partial output.
- Existing tests cover flat spectra, a dominant bin, gain invariance away from the floor, Bark-edge isolation, silence, insufficient bins and malformed inputs. They do not yet establish invariance across FFT sizes, windows, off-bin tones, or matched physical peak widths.

Promotion blockers and next experiments:
1. Define a versioned PSD provenance contract including window identity and normalization, hop, one-sided convention and units. Reuse upstream metadata if it already exists; do not duplicate it blindly.
2. Replace or formally justify fixed-bin peak neighbourhoods. Preferred experiment: express the neighbourhood in Hz (or Bark width), then sweep FFT sizes and sample rates with the same physical tone/peak shape. Compare peak prominence and band-edge behavior.
3. Add off-bin, window-main-lobe, leakage, plateau/tie, multi-tone spacing and matched-energy noise fixtures.
4. Keep the extractor in the test/research layer until the above numerical contract is stable. No masking-strength or production audio behavior may depend on it.

These are engineering audit findings, not evidence of a perceptual tonality classifier. Synthetic PSD fixtures validate estimator mechanics only.

### Resolution counterfactual result — 2026-12-22

A deterministic PSD-level counterfactual was added to the Tonal research test. It uses a Gaussian-shaped spectral peak with a fixed physical standard deviation of 30 Hz, centred near 1 kHz, against a constant floor. Only FFT size changes (4096, 8192, 16384 at 48 kHz); the current estimator keeps its default two-bin neighbour radius.

An independent scalar calculation predicts approximate peak-prominence values of:
- 4096: 0.80 dB
- 8192: 0.21 dB
- 16384: 0.05 dB

The spread is about 0.75 dB despite identical physical peak width and amplitude. The regression test asserts that this spread remains observable in the current implementation. This is a characterization test, not a desired invariant and not a perceptual result. It intentionally makes the present limitation explicit; when the estimator is redesigned around a declared physical neighbourhood, replace this assertion with a resolution-stability oracle.

This fixture operates directly on constructed PSD arrays. It does not model window leakage, FFT main-lobe shape, or a complete time-domain windowed-signal analysis. Those remain separate experiments.


### Fixed-physical-width neighbourhood prototype — 2026-12-22

A test-only comparison now evaluates a second local-reference definition on the same fixed-30-Hz Gaussian PSD peak at 48 kHz and FFT sizes 4096, 8192 and 16384. The prototype averages neighbouring PSD samples within a 30 Hz half-width, excluding the peak bin. It is compared with the current production-shaped research extractor's fixed two-bin radius.

The regression requires the fixed-Hz prototype's prominence spread to remain below 0.2 dB across those three resolutions, while the fixed-bin reference remains above 0.5 dB. This demonstrates that a physical-width neighbourhood can remove most of the *specific fixed-PSD-shape resolution confound*.

Limits:
- This is a controlled PSD-level Gaussian fixture, not a time-domain windowed signal.
- The prototype does not compensate for window main-lobe shape, leakage, scalloping loss, or off-bin peak placement.
- A 30 Hz half-width is an experimental setting, not a selected universal parameter. It may be inappropriate at low frequencies, near Bark-band edges, or for closely spaced partials.
- The prototype is not wired into the extractor, evidence contract, masking model, or production audio path.

Repository source-tree audit at this commit found no canonical production FFT/PSD implementation under `src/`; the production Bark module consumes band-oriented data, while FFT/PSD fixtures and KISS FFT usage are test-side. Therefore there is currently no production PSD/window metadata contract to reuse. Do not invent a duplicate production contract or silently add window assumptions to `TonalityPsdView`.

Next experiment: compare fixed-Hz and window-main-lobe-aware references on time-domain single tones, two-tone pairs with controlled spacing/level, and matched-energy narrow-band noise. A candidate should only advance if it preserves close-partial discrimination while remaining stable across FFT size, sample rate and window. Keep all candidate calculations test-side until a real upstream PSD producer and its metadata are identified.


### Close-partial and matched-energy noise counterfactuals — 2026-12-22

Two additional deterministic PSD-level research tests now characterize how the fixed-physical-width reference behaves in distinct spectral conditions.

**Two-tone spacing probe**
- Constructed two equal-amplitude Gaussian spectral lobes (3 Hz standard deviation) around 1 kHz, with separations of 20 Hz and 80 Hz.
- Measured the lower component's prominence against the experimental 30 Hz half-width local reference.
- The test requires the 80 Hz pair's lower-peak prominence to exceed the 20 Hz pair by more than 3 dB.
- This checks that the reference does not erase all spacing sensitivity. It does not establish a universal resolvability threshold: both lobe shapes are idealized PSD fixtures, not windowed time-domain sinusoids, and the result depends on the selected 30 Hz reference width.

**Matched-energy concentration probe**
- Constructed a narrow Gaussian spectral tone near 1 kHz and deterministic pseudo-random positive spectral energy distributed across the same Bark band.
- Normalized the noise fixture's total in-band PSD sum to the tone fixture's sum.
- The test requires the tone's partial spectral flatness to be lower than the matched-energy noise fixture's.
- This validates the direction of a mathematical concentration descriptor under this controlled fixture. It does not establish perceptual tonality, audibility, masking strength, or a tone/noise classifier.

**CI and correction record**
- Initial commit `96139c9c603ea73300443865ceb53673cec3429e` failed the Tonal test on both Linux and Windows at the fixture assertion that both in-band energy sums were positive. Build/configuration succeeded; the other test targets and platform jobs passed.
- Root cause: the initial fixture selected the wrong Bark band for the 1 kHz tone/noise comparison, leaving the selected band without the expected fixture energy. The corrected fixture explicitly locates the Bark band containing 1 kHz. Its noise-energy sum includes all PSD bins, but bins outside the selected band are zero by construction, so this is equivalent to summing the in-band fixture.
- Corrected commit `bafa5c73714321ba7001b8f45f69ec13aadc8bf1` passed Linux unit tests, Windows unit tests, Android NDK build, Flutter FFI validation, and dataset-contract validation. macOS remains skipped by workflow configuration. CI run: https://github.com/Cryptic-Systems/Psychic/actions/runs/51031324512

**Interpretation and next gate**
These probes add useful adversarial coverage but do not validate the 30 Hz reference as a general estimator. In particular, a close second partial can contribute to the local reference and depress the measured prominence; a wider pair is more isolated. A fixed width may therefore trade resolution stability against close-partial discrimination. Do not tune the width to make these two fixtures pass and then call it perceptually correct.

Next, build time-domain two-tone fixtures at controlled frequency spacing and relative level, render them through multiple windows and FFT sizes, and compare measured PSDs against the direct-PSD fixtures. Include matched-bandwidth noise and band-edge cases. Report both partials' prominence, SFM, peak-bin stability and abstention/support. Keep all candidate estimators test-side; do not change the extractor, evidence contract, masking model or production audio path until a canonical PSD producer and its window/normalization metadata are identified and numerical acceptance criteria are independently justified.


### Time-domain two-tone resolution probe — 2026-12-22

A further test renders two sinusoids in the time domain, applies either a rectangular or symmetric Hann window, runs the test-only radix-2 FFT, and counts dominant local maxima in the 900–1100 Hz analysis region. The weaker component has half the amplitude of the stronger component; maxima below 5% of the region's strongest power are ignored to avoid counting low-level numerical/sidelobe ripples as resolved partials.

The deterministic assertions are:
- At 4096 samples, a 20 Hz pair yields one dominant local maximum for both windows.
- At 4096 samples, an 80 Hz pair yields two dominant local maxima for both windows.
- At 8192 samples, a 20 Hz pair yields two dominant local maxima for both windows.

This demonstrates that resolvability depends jointly on partial spacing, analysis duration/resolution and window response. It is a characterization oracle for these exact synthetic conditions, not a universal resolution threshold or a perceptual masking rule. It does not validate the fixed-30-Hz local-reference estimator, because the test counts dominant maxima rather than evaluating a candidate prominence formula.

CI for code commit `f0c709d2fb05e4e516b00398fbbc02431b2df2c2` passed Linux and Windows unit tests, Android NDK build, Flutter FFI validation and dataset-contract validation; macOS was skipped by workflow configuration. Run: https://github.com/Cryptic-Systems/Psychic/actions/runs/51034500481

The next meaningful estimator experiment is to compute prominence and concentration for both components on these same time-domain fixtures, then compare fixed-bin, fixed-Hz and window-main-lobe-aware references across the FFT/window grid. Keep peak-count resolution evidence separate from prominence evidence; one must not be used as a substitute for the other. A candidate still needs band-edge, matched-bandwidth noise, relative-level and independent fixture tests before any promotion.


### Rendered-pair prominence comparison — 2026-12-22

The time-domain two-tone fixture now also evaluates the experimental fixed-30-Hz local-reference prominence for the weaker component. It renders the same two sinusoids (1:0.5 amplitude ratio) through rectangular and symmetric Hann windows at FFT sizes 4096, 8192 and 16384. For each expected weaker-component region, the strongest bin within +/-12 Hz of its nominal frequency is selected, then compared with the mean PSD in a +/-30 Hz neighbourhood excluding the selected bin.

Across all six FFT/window combinations, the 80 Hz-separated pair's weaker-component prominence must exceed the 20 Hz pair's value by more than 3 dB. Linux and Windows unit tests both pass this regression, as do Android NDK, Flutter FFI and dataset-contract validation. macOS is skipped by workflow configuration. CI: https://github.com/Cryptic-Systems/Psychic/actions/runs/51035992591

Important interpretation:
- For the 20 Hz pair at the shortest FFT, the weaker-component search region can select energy on a shared/merged lobe or shoulder; it is not proof that an independent local maximum exists. Peak-count and prominence diagnostics therefore remain separate.
- The test demonstrates discrimination between these two controlled renderer settings, not a general resolution threshold or a calibrated tonality score.
- The +/-12 Hz target-region search and +/-30 Hz reference are fixture parameters, not validated production settings.
- The reference includes spectral energy from the other partial for close spacing, which is part of the observed interaction. No attempt is made to subtract or model that contribution.
- No extractor, masking-strength, evidence-contract or production-audio behavior was changed.

Next: measure both components' peak location error, target-region prominence, SFM and concentration under relative-level sweeps and matched-bandwidth noise; include off-bin frequencies and band edges. Then compare the fixed-Hz reference with a window-response-aware spectral-template fit. A simple distant sideband/annulus reference is not assumed to be better: window sidelobes and near-zero Hann regions can make its denominator highly unstable. Any estimator candidate must demonstrate robustness across independent phases/seeds, windows, FFT sizes, sample rates and close-partial spacing before promotion.


### Relative-level counterfactual — 2026-12-22

A deterministic PSD-level two-partial fixture now holds the upper 1.04 kHz component at unit amplitude and sweeps the lower 960 Hz component through amplitudes 0.125, 0.25, 0.5 and 1.0. Both partials use the same narrow 3 Hz Gaussian spectral shape over a small numerical floor. For each condition, the lower-component peak is selected within a +/-6 Hz target region and evaluated with the experimental +/-30 Hz fixed-Hz local reference.

The test checks that measured lower-component prominence increases strictly with its constructed amplitude and that the selected peak remains within the target region. This is an ordering check for this exact PSD construction, not a calibrated level estimator, a general two-tone solution, or a perceptual masking experiment. It does not cover time-domain phase interactions, window leakage, off-bin placement, or matched-bandwidth noise; those remain separate required counterfactuals.

No production extractor, evidence contract, masking-strength mapping or audio path is changed. The candidate remains research-only pending time-domain relative-level sweeps, independent phases, off-bin and band-edge tests, and a canonical upstream PSD/window metadata contract.
