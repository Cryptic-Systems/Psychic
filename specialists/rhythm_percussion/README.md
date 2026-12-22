# Rhythm Specialist — First Measurement Baseline

**Status:** initial research implementation; not a trained classifier  
**Feature schema:** `rhythm-percussion-features-0.2.0`  
**Taxonomy reference:** `rhythm-percussion-v0.1`

## What exists

`specialists/rhythm_percussion/features.py` provides a deterministic, pure-Python, mono-waveform analysis path with:
- frame RMS envelope;
- positive envelope-change onset-strength proxy;
- refractory local-peak event count and onset density;
- normalized onset-envelope autocorrelation over a broad pulse-rate range;
- sparse, normalized Goertzel spectral profiles and positive spectral-flux diagnostics;
- explicit support and abstention metadata.

The extractor rejects non-finite samples and invalid geometry. Short excerpts, silence and clips without detectable envelope rises abstain instead of returning invented rhythm measurements.

## What the measurements mean

These are low-cost signal diagnostics, not a perceptual rhythm model:
- `onset_density_hz` counts selected peaks in a positive RMS-envelope difference signal per second;
- `onset_strength_peak` is the largest positive RMS-envelope step;
- `envelope_rms_cv` describes variation in frame RMS;
- `pulse_periodicity` is the strongest normalized autocorrelation over the configured broad lag range;
- `pulse_rate_hz` is the reciprocal of that lag, when a supported peak exists;
- `detected_envelope_events` is a peak count after a fixed 80 ms refractory interval.

The onset signal is intentionally simple and can miss quiet attacks, merge dense attacks, or respond to amplitude modulation. A smooth amplitude-modulated sustained tone is an explicit adversarial counterexample: it can produce periodic envelope rises without discrete percussion attacks. A sparse normalized spectral-flux descriptor is now added as a complementary cue: it compares coarse spectral shape between adjacent frames and is less sensitive to smooth gain modulation that preserves spectral shape. It is not a full-resolution spectral-flux implementation, and spectral changes can still arise from pitch motion, timbre changes, noise, or overlapping sources. Autocorrelation can select subdivisions, multiples, or periodic content unrelated to a listener's perceived beat. Mono analysis cannot establish stereo behaviour or instrument identity.

No BPM, meter, kick/snare identity, genre, swing, groove quality, or human-perceived dominance is inferred. In particular, low-frequency energy is not labelled as kick and this extractor does not substitute for Bass.

## Tests

`tests/test_rhythm_percussion_features.py` covers:
- periodic synthetic click-train recovery within a broad tolerance;
- silence and short-clip abstention;
- invalid input rejection;
- explicit non-classification boundary;
- gain-invariance checks for normalized descriptors;
- a smooth amplitude-modulation counterexample showing that periodic envelope rises are not equivalent to percussion attacks;
- a matched click-train versus amplitude-modulated-tone comparison for sparse spectral-flux response.

The Rhythm output can be serialized through `to_shared_evidence_record`, which preserves measured provenance and abstention without inventing calibrated confidence. The tests also verify that this adapter satisfies the shared specialist contract.

The tests are mechanical synthetic checks. They establish deterministic behaviour on constructed signals, not perceptual validity or generalization to music.

## Next validation steps

1. Verify this test suite in repository CI on the exact feature commit.
2. Add counterfactual tests for amplitude modulation without attacks, dense attacks, swing-like timing, tempo changes, sustained tones, and noisy/percussive mixtures.
3. Expand spectral-flux counterfactuals across pitch glides, vibrato, inharmonic partials, noise, overlapping sources, and sample-rate changes; the current sparse profile is only a first diagnostic comparison.
4. Test feature stability under gain, compression, noise, sample-rate and excerpt-boundary changes.
5. Only after the measurement audit, design candidate Silver proxies. Human Gold remains independently reviewed under the taxonomy pilot.
6. Keep the current output diagnostic-only until a reviewed, artist-grouped dataset supports independent evaluation.

## Runtime boundary

This implementation materializes its input and is intended for offline/worker analysis. It must not be called from a real-time audio callback. Any future callback-facing integration must use bounded preallocated buffers and defer analysis to a worker.
