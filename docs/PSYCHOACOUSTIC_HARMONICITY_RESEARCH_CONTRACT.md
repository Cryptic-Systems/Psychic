# Psychoacoustic Harmonicity Estimator — Research Contract

Status: bounded test-side research implementation. Not linked into `dsp_engine`, not a perceptual label, and not a masking-strength controller.

## Purpose and separation

Tonality and harmonicity are different evidence dimensions. Partial spectral flatness and peak prominence describe spectral concentration; harmonicity asks whether multiple resolved spectral peaks are consistent with integer multiples of one candidate fundamental. A single strong sinusoid is insufficient evidence to infer a unique fundamental, and an inharmonic set can remain highly peak-like.

## Input and output

The estimator consumes a finite, non-negative one-sided PSD in caller-declared power-per-Hz units, with even FFT size and matching bin count. It returns a candidate fundamental, matched harmonic count, highest matched harmonic index, and a bounded harmonic-peak-power fraction. The fraction is calculated from retained local-peak PSD values and is not a calibrated auditory quantity.

## Candidate and scoring procedure

1. Scan interior bins for strict local maxima above the configured PSD floor. Equal-valued flat plateaus are excluded rather than assigned an arbitrary centre.
2. Retain at most 128 strongest peaks in deterministic descending-power order.
3. Generate candidate fundamentals by dividing each retained peak frequency by integer indices 1 through the configured maximum harmonic count.
4. For each candidate, match expected integer multiples to the nearest retained peak within a tolerance expressed in FFT bins. The tolerance must remain less than half the candidate fundamental to avoid overlapping harmonic match regions.
5. Score a candidate as (matched peak power / total retained peak power) multiplied by (matched peak count / retained peak count).
6. Return a valid estimate only when at least the configured minimum number of distinct harmonics match. Otherwise abstain.

The bounded search has at most 128 × 64 candidates, each checking at most 64 harmonics against 128 retained peaks. It is worker-side research work, not callback work.

## Limitations and interpretation

- The candidate search is grid/FFT-resolution dependent; off-bin leakage, window main-lobe width, and close partials affect peak locations.
- A maximum of 128 peaks can omit weaker partials in dense spectra.
- The score considers retained peak power, not total broadband energy, phase coherence, auditory filters, or human pitch perception.
- Harmonic series can have missing fundamentals; this estimator may recover a subharmonic candidate, but ambiguity is not fully quantified.
- Inharmonic spectra can accidentally contain two or more peaks within tolerance; confidence must not be inferred from the score alone.
- The current output does not estimate inharmonicity coefficients, pitch salience, or temporal stability.
- Synthetic fixtures verify mathematical construction only, not perceptual validity.

## Acceptance tests

- Equal-energy harmonic and inharmonic peak sets.
- Missing-fundamental recovery from partials 2..N.
- Off-bin peak quantization under an explicitly bounded bin tolerance.
- Flat broadband pedestal and a weak spurious local peak.
- Single-peak abstention and insufficient harmonic evidence.
- Silence, malformed PSD, non-finite values, invalid configuration.
- Deterministic peak cap and bounded candidate search.
- The baseline fixtures exercise one FFT resolution, one off-bin fundamental, and one simple broadband pedestal; they are not comprehensive noise-floor or window sweeps.
- A separate deterministic grid-sensitivity fixture tests ideal quantized peak locations at 48 kHz with FFT sizes 2048, 4096, 8192, 16384, and 32768. It requires all five harmonic peaks to match and limits fundamental error to one bin width at each resolution.
- A separate time-domain fixture synthesizes a five-partial 223.4 Hz signal and processes it through the isolated test-side KISS FFT at 48 kHz, using rectangular and Hann windows at FFT sizes 2048, 4096, 8192, and 16384. It requires at least four matched harmonics and a fundamental error within two bins.
- The window fixture is a deterministic estimator-regression check, not a perceptual test. It does not establish a universally optimal window, calibrated amplitude accuracy, or robustness to arbitrary transients/noise. Its two-bin tolerance is a test acceptance bound, not a measured confidence interval.
- A seeded time-domain noise sweep uses a fixed xorshift32 sequence (seed 0x6d2b79f5), a five-partial 223.4 Hz signal, Hann window, 4096-point FFT, and controlled SNR levels of 60, 40, 30, 20, 10, and 0 dB. It logs status, estimated f0/error, matched harmonic count, retained peak count, and score for each level. The same noise realization is amplitude-scaled across levels. Only the 40/60 dB control cases have a recovery assertion; noisier cases intentionally permit either a valid estimate or an explicit abstention so the measured transition is not preordained. This is a deterministic algorithm stress fixture, not a human masking/noise-perception experiment.
- A stiff-string-inspired inharmonicity sweep synthesizes six partials with frequencies `n*f0*sqrt((1+B*n^2)/(1+B))`, preserving the first partial at 223.4 Hz. It uses a Hann window, 8192-point FFT at 48 kHz, a two-bin peak tolerance, and B values 0 through 0.02. The zero-inharmonicity control must recover the fundamental; the deliberately strong B=0.02 control must abstain for insufficient harmonic evidence. Intermediate values are logged rather than assigned a presumed universal threshold. This is an estimator stress test using a simplified partial-frequency model, not a calibrated model of all strings or a perceptual boundary.
- A separate transient-sensitivity fixture synthesizes six partials at 223.4 Hz in a fixed 16384-sample frame (48 kHz), applies a Hann analysis window, and sweeps active durations of 12.5%, 25%, and 50% at beginning/middle/end placements, plus exponential decay-envelope constants of 5%, 15%, 35%, and 75% of the active interval. It logs status, f0 error, matched harmonics, retained peaks, and score. Only the steady full-frame control has a strict recovery assertion; transient cases intentionally record estimator behavior without imposing an unmeasured universal duration/onset threshold. This characterizes a simplified amplitude-envelope model, not real instrument attacks or perceptual masking.
- Later work: comparison with published listening data.

## Integration boundary

No production linkage, callback use, automatic masker-strength adjustment, or operational sound classification is permitted by this research prototype. Any later perceptual model needs separate source provenance, independent numerical oracles, calibrated domains, uncertainty handling, and perceptual validation.
