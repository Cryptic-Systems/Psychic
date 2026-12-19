# Psychoacoustic Foundation — Design Contract v0.1

Status: research specification; not an implementation or a perceptual model.

## Purpose

Establish a deterministic, real-time-conscious acoustic feature contract that can support a later Bark-band masker and, independently, future learned estimators. This work is isolated on `research/psychoacoustic-foundation`. It does not change the production audio path, Resonate, shared platform interfaces, or existing spatial-production experiments.

## Architecture boundary

The existing engine exposes a single-audio-thread processing contract through `dsp_process*` and applies control-mailbox updates at process-block boundaries. The psychoacoustic analyzer is initially an **asynchronous observer**:

1. The audio processing path may copy a bounded, preselected sample block into preallocated SPSC storage.
2. A non-real-time analysis worker consumes samples and performs windowing, FFT, Bark aggregation, and later masking calculations.
3. The worker publishes a complete immutable result snapshot.
4. Consumers read the latest complete snapshot without waiting. A stale or unavailable snapshot is explicitly invalid; the callback never waits for fresh analysis.

The analysis worker must be created, configured, and stopped outside the audio callback. No thread creation, allocation, deallocation, mutex, condition-variable wait, logging, file/network I/O, FFT planning, or unbounded loop is permitted in the callback.

The callback-side copy must have a strict frame bound. If the ring has insufficient space, the producer drops the new analysis frame, increments a bounded/atomic drop counter, and continues audio processing unchanged. It must not block or overwrite unread data.

Important existing-engine caveat: the current `RingBuffer` is dynamically allocated at construction and is SPSC, but its `clear()` mutates shared storage and is not a concurrent reset operation. Its atomic index type is not guaranteed lock-free on every target merely because it uses `std::atomic<size_t>`. The new component must not call `clear()` while producer and consumer are active, and must verify required atomics are lock-free on supported targets or choose a suitable index representation. The existing CoreAudio backend also has callback-dispatch locking; this project does not claim to solve or certify all existing backend callback behaviour.

## Signal and spectral conventions

- Input is finite, normalized floating-point PCM. Non-finite samples are rejected/zeroed according to an explicit counter policy before analysis; they must never propagate NaNs into published features.
- Analysis is channel-aware. The first version reports per-channel Bark energy and a separately documented mono/downmix summary; it must not silently sum correlated stereo channels or imply that mono energy preserves spatial information.
- FFT input is windowed. Window type, length, hop, FFT length, zero-padding, and sample-rate are configuration fields recorded with every result.
- FFT output uses a one-sided power spectrum with documented normalization. Integrated spectral power must agree with the time-domain windowed mean-square value within a tested numerical tolerance (Parseval-style regression).
- Energy is represented as linear power internally. dB conversion is performed only at defined output boundaries, with a documented floor and finite-value behaviour.
- dBFS convention: 0 dBFS corresponds to an RMS value of 1.0; therefore a full-scale sine has approximately -3.0103 dBFS RMS. The convention must be stated in API and telemetry names.
- No sample-rate conversion is implicit inside the analyzer. The configured sample rate is authoritative; unsupported configurations are rejected or marked invalid.

## Bark-band mapping

Version 0.1 uses 24 nominal one-Bark bands spanning Bark coordinates [0, 24). The frequency-to-Bark mapping is the Zwicker approximation:

`z(f) = 13 atan(0.00076 f) + 3.5 atan((f / 7500)^2)`

where `f` is in Hz and `z` is in Bark.

Band `i` covers `i <= z(f) < i+1`, for `i = 0..23`. Frequency boundaries are obtained by a deterministic monotonic numerical inversion of this mapping and cached during analyzer configuration, never in the callback. The implementation must document inversion tolerance and test monotonicity and boundary round-trips.

The 24 bands are nominal. The usable upper frequency is limited by Nyquist; bands with no represented spectral support are invalid, not zero-energy observations. A per-band validity mask is mandatory. The exact bin-to-band integration policy (center assignment versus fractional-bin overlap) is an implementation decision that must be fixed, documented, and tested before the feature schema is frozen. Fractional overlap is preferred where it can be implemented deterministically without material cost.

The Bark representation is a psychoacoustically motivated frequency grouping, not proof of perceptual masking, critical-band audibility, or source separability.

## Analysis configuration: intentionally not frozen yet

Do not hardcode an FFT size or hop size before measuring the engine's actual callback block sizes, target sample rates, and latency budget. Candidate configurations must be benchmarked at the supported sample rates and block sizes. Report:
- window duration and hop duration in milliseconds;
- algorithmic observation delay and feature age;
- worker execution-time distribution and worst observed time;
- callback copy-time worst observed time;
- ring occupancy, overflow/drop count, and stale-result count;
- memory footprint and CPU use.

A 24-band output does not imply that every FFT configuration resolves low-frequency bands equally well. Low-frequency resolution, transient smearing, and analysis delay are explicit trade-offs.

## Output contract (conceptual v0.1)

A published snapshot must carry:
- schema/version and monotonically increasing frame identifier;
- sample rate, channel count, FFT/window/hop configuration;
- window start/end sample positions or equivalent monotonic timing;
- per-channel linear band power for 24 bands;
- per-channel band dBFS values where valid;
- validity mask and explicit status (valid, partial-band-support, insufficient-input, invalid-input, stale);
- input non-finite/clipping counters and ring-drop telemetry;
- analysis age / sequence information sufficient for consumers to reject stale data.

No consumer may interpret an invalid band as silence. No consumer may use a partially valid snapshot without checking its validity mask and status.

## Masking model boundary

The deterministic masker is implemented as a separate pure calculation over validated Bark-band energies in `src/audio/psychoacoustic/masking.{h,cpp}`. `MaskingModelConfig` requires caller-supplied energy-domain spreading weights and absolute-threshold power values. The matrix is directional: `weight[target_maskee][source_masker]`. The calculation sums valid masker contributions in linear power, applies a configurable dB offset as a power multiplier, and takes the maximum of that result and the supplied absolute threshold. Unsupported target bands remain invalid. No coefficient preset is provided: the implementation is a mathematical engine, not a calibrated perceptual model. Its contract distinguishes:
- excitation/spreading estimate;
- absolute-threshold contribution, if included;
- masking threshold;
- masker-to-maskee relationship and directionality;
- configurable offsets and calibration parameters.

A spreading matrix is not, by itself, a complete psychoacoustic model. The current implementation is static simultaneous masking only; it does not model temporal masking, tonality/noisiness-dependent masker strength, binaural effects, or loudness. Coefficients and absolute thresholds must be sourced, versioned, unit-checked, and validated before a perceptual accuracy claim. Any ISO/MPEG-derived coefficients must have their exact source, equations, assumptions, units, and licensing/provenance documented. Do not claim standards compliance from a similar-looking slope table. Tonality/noisiness treatment, absolute threshold of hearing, temporal masking, and binaural effects are separate model decisions and are not silently implied by a static 24x24 matrix.

Masking output is initially diagnostic/shadow-mode only. It must not automatically alter auto-bass, EQ, gain, or the shared headroom budget in this stage. Perceptual masking and peak/headroom constraints are distinct quantities.

## Threading and publication requirements

- SPSC producer and consumer ownership is explicit and tested.
- No concurrent ring reset; reset requires a stopped/quiescent lifecycle or a separately proven protocol.
- All callback-visible memory is allocated and initialized before processing starts.
- Callback work is bounded by a fixed maximum number of samples and copies.
- Published results are immutable for their full reader lifetime. A mailbox must include a safe reclamation/lifetime strategy; atomic pointer exchange alone is insufficient if the writer can free an object still being read.
- Prefer fixed-size snapshots and a proven bounded publication scheme over heap-owned snapshots.
- Required atomics must be checked for lock-free support on every target where callback use is proposed.
- Drop-newest is the initial overflow policy; audio output is never delayed or modified by analysis overflow.
- Analysis failure, worker lag, invalid input, or missing snapshots must fail open: audio processing continues unchanged.

## Validation gates

1. Mathematical tests: Bark mapping monotonicity, boundary inversion, band support, FFT normalization, finite-value handling, silence, impulses, tones at/around band boundaries, and broadband noise.
2. Determinism tests: identical input/configuration yields identical features within defined floating-point tolerances.
3. Concurrency tests: producer/consumer stress, wraparound, full/empty transitions, drop accounting, lifecycle/reset discipline, and publication lifetime.
4. Real-time tests: allocation and lock instrumentation around the callback-side producer path; bounded copy timing and no waits.
5. Platform tests: all supported CI targets, with lock-free atomic capability reported rather than assumed.
6. Audio safety: enabling/disabling observation produces bit-identical audio output (or an explicitly justified tolerance if existing engine behaviour prevents bit identity).

No callback integration or production feature flag is added until the analyzer's callback-side path passes these gates. No learned model is trained from these features until the schema is stable and the distinction between telemetry, baseline-generated targets, and human perceptual labels is preserved.

## Explicit non-goals

- No claim of perceptual ground truth from Bark energy.
- No claim that real-world telemetry is masking ground truth.
- No automatic audio processing decisions.
- No raw audio retention, upload, or repository commits.
- No Resonate or shared-platform integration.
- No merging this research branch into `main` without explicit approval.

## Open decisions before implementation

1. Confirm supported sample rates and actual callback block-size range from engine/backend configuration.
2. Select FFT implementation and verify its license, portability, allocation behaviour, and deterministic configuration.
3. Benchmark candidate FFT/window/hop combinations against latency and low-frequency resolution requirements.
4. ~~Freeze the bin-to-band integration rule and normalization tests.~~ Initial rule implemented: integrate one-sided mean-square bin power over half-width endpoint and full-width interior Voronoi cells, distributing by fractional overlap into nominal Bark bands. Preserve energy above Bark 24 in an explicit unmapped-power output. This assumes piecewise-constant power density within each FFT-bin cell; it is an integration convention, not a psychoacoustic truth claim. Validate against independent spectral oracles and add boundary-focused tests before relying on it.
5. Choose and test a bounded SPSC/publication implementation; do not assume the existing ring's reset or atomics satisfy every target.
