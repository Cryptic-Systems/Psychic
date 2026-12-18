# Psychoacoustic Acoustic Calibration Contract

Status: design contract only. No SPL estimator, calibration UI, runtime conversion, or production audio-path behavior is implemented by this document.

## Purpose

Level-dependent masking candidates expressed in dB SPL cannot be applied directly to Psychic's normalized PCM or Bark mean-square power. Digital level and acoustic sound pressure are different quantities. A conversion is valid only when an explicit calibration describes the complete signal path from the analysis tap to a defined acoustic measurement position.

If that calibration is absent, stale, incomplete, or incompatible with the current route, SPL-dependent calculations must report unavailable / not_observable. They must not silently substitute dBFS, assume a DAC gain, infer speaker/headphone sensitivity, or use a guessed offset.

The companion [Calibration Validation Matrix](PSYCHOACOUSTIC_CALIBRATION_VALIDATION_MATRIX.md) specifies the software test cases, numerical fixtures, validity states, uncertainty checks, and implementation gates.

## Quantity and unit boundaries

| Quantity | Meaning | Unit / convention |
|---|---|---|
| PCM sample | Normalized digital sample at the declared analysis tap | dimensionless, nominally [-1, 1] |
| PCM RMS | Root-mean-square sample amplitude over a declared window | dimensionless |
| Digital level | 20 log10(x_rms), relative to RMS full scale 1.0 | dBFS amplitude |
| Bark band power | Integrated one-sided mean-square digital power using the analyzer's documented normalization | normalized digital mean-square power |
| Bark band level | 10 log10(P_band), relative to full-scale mean-square power 1.0 | dBFS power |
| Acoustic pressure | RMS sound pressure at a specified measurement position | Pa |
| Sound pressure level | 20 log10(p_rms / 20 µPa) | dB SPL |

dBFS amplitude and dBFS power differ by a factor of two in logarithmic conversion. The analyzer must preserve its chosen convention and must not relabel one as the other. The current foundation contract defines RMS full scale as 1.0; a peak-1.0 sine therefore measures approximately -3.0103 dBFS RMS. Do not silently substitute a full-scale-sine convention.

A scalar reference calibration can be valid only for the signal path, channel, operating gain, measurement position, and frequency conditions for which it was measured. A single broadband offset is not automatically a valid per-Bark calibration.

## Calibration profile requirements

A future profile must be immutable once published and carry, at minimum:

- Schema version and stable profile identifier.
- Profile creation time, creator/tool provenance, and calibration status.
- Analysis tap identity and exact digital reference convention (PCM format, full-scale definition, windowing and power normalization).
- Output device identity, endpoint/route identity, channel mapping, hardware and software gain state, and transducer identity where available.
- Measurement position (for example, a defined ear reference point or microphone position); the position must be explicit, not inferred.
- Reference signal description and measured digital reference level at the analysis tap.
- Measured acoustic reference level in dB SPL, with frequency, bandwidth, weighting, averaging/window method, and measurement duration.
- Per-channel calibration data. If frequency-dependent corrections are supplied, the band edges/mapping and interpolation convention must match the analyzer configuration.
- Measurement instrument and microphone identity, calibration status/date, measurement-chain details, and stated uncertainty.
- Validity conditions and invalidation triggers.

The profile must not contain raw audio. Store only calibration metadata and derived numeric calibration values required for conversion.

## Proposed representation (not implemented)

The following is a conceptual contract, not a committed C++ API:

\`\`\`cpp
enum class AcousticCalibrationStatus {
    unavailable,
    valid,
    stale,
    incompatible_route,
    incompatible_analysis_config,
    insufficient_frequency_coverage,
    invalid_measurement,
    validity_unconfirmed,
    uncertainty_exceeded
};

struct AcousticCalibrationProfile {
    unsigned schema_version;
    ProfileId id;

    AnalysisTapDescriptor analysis_tap;
    OutputRouteDescriptor output_route;
    MeasurementPosition measurement_position;
    ReferenceMeasurement reference;
    ChannelCalibration channel_calibration[MAX_CHANNELS];

    CalibrationProvenance provenance;
    CalibrationValidity validity;
};

struct CalibratedBandLevel {
    float spl_db;
    float uncertainty_db;
    AcousticCalibrationStatus status;
};
\`\`\`

The real implementation should use bounded, validated storage and explicit ownership. The sketch intentionally omits serialization, device APIs, and thread-safety details.

## Conversion semantics

For each supported channel and Bark band, a future calibrated conversion may use:

\[
L_{band,SPL} = L_{band,dBFS} + C_{channel,band}
\]

where C_channel,band is a measured correction for the exact analyzer normalization, analysis tap, output route, transducer, channel, measurement position, and frequency band.

This equation is permitted only when the calibration procedure has established that the correction maps the analyzer's digital band-level convention to acoustic SPL under the profile's stated operating conditions. It is not a generic constant and must not be derived from headphone/speaker product specifications alone.

If only a single reference tone or scalar offset was measured, the profile must declare its limited frequency coverage. Bands outside that coverage remain unavailable; do not extrapolate silently.

The uncertainty of the calibration must propagate to the output. If the downstream masking model requires a level precision tighter than the profile can support, return uncertainty_exceeded and abstain.

## Mandatory invalidation rules

A profile becomes invalid or requires explicit revalidation when any relevant condition changes, including:

- Output device, endpoint, transducer, channel routing, or listening/measurement position changes.
- OS volume, application gain, hardware gain, DSP/EQ, spatial processing, or other gain-affecting signal-chain state changes outside the profile's declared tolerance.
- Mute/unmute or channel balance changes when they affect the calibrated path.
- Analysis tap, sample format, full-scale convention, Bark mapping, FFT/window normalization, or band definitions change.
- Calibration expires, instrument calibration expires, or provenance/measurement metadata is incomplete.
- Environmental or physical changes invalidate the declared measurement conditions.

Where the platform cannot reliably observe a relevant state, the system must report validity_unconfirmed. It must not assume the profile remains valid.

## Runtime and safety boundary

- Calibration lookup and profile validation must occur off the audio callback.
- The callback must not perform SPL conversion, profile parsing, device queries, allocation, locking, I/O, or logging.
- A worker may publish a validated immutable calibration snapshot using a separately reviewed lifetime-safe publication mechanism.
- Every result carries profile identity/version, route identity, measurement position, uncertainty, and status.
- No valid snapshot means no SPL-dependent spreading result.
- Calibration must never change the audio signal or trigger automatic EQ, gain, bass, headroom, or spatial adjustments in this research stage.
- No live raw audio is retained or uploaded for calibration.

## Validation gates before implementation

1. Metrology procedure: define a reproducible reference measurement procedure and acceptable instrument uncertainty.
2. Reference convention: independently verify the digital RMS/power normalization and the SPL reference calculation.
3. Frequency coverage: establish how per-channel, frequency-dependent calibration is measured and represented; define behavior for uncovered bands.
4. State tracking: identify which route/gain changes each supported platform can observe. Unknown state must invalidate or make validity unconfirmed.
5. Uncertainty propagation: specify how measurement and interpolation uncertainty affect the level-dependent masking model.
6. Independent tests: test known synthetic digital levels against externally supplied calibration fixtures; include missing, stale, mismatched, incomplete, and out-of-coverage profiles.
7. Concurrency and real-time review: prove immutable snapshot lifetime safety and ensure callback work remains bounded and non-blocking.
8. Shadow-only evaluation: compare calibrated level-dependent estimates diagnostically before any perceptual claim or downstream use.

Passing mathematical tests does not validate the physical calibration procedure. Passing calibration fixtures does not establish perceptual masking accuracy. Those are separate evidence gates.

## Current decision

Keep the existing Schroeder candidates and Bosi–Goldberg level-dependent equations as research references. Do not connect the level-dependent candidate to normalized Bark power until a valid SPL calibration path exists. The existing masker_strength_db adjustment remains a separate synthetic control and must not be interpreted as SPL or as a level-dependent spreading law.
