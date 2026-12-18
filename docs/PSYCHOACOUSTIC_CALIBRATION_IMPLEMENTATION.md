# Psychoacoustic Calibration Layer — Initial Implementation Record

Status: pure host-side research implementation. No device integration, persistence, runtime snapshot publication, or callback integration.

Branch: `research/psychoacoustic-foundation`

## Implemented

- `src/audio/psychoacoustic/calibration.h/.cpp` provides a fixed-size profile and runtime-evidence contract.
- PCM RMS amplitude dBFS uses reference amplitude 1.0: (20\log_{10}(x_{RMS})). A peak-1 sine is approximately -3.0103 dBFS RMS.
- Bark mean-square power dBFS uses reference power 1.0: (10\log_{10}(P)). Amplitude and power levels have distinct functions and result semantics.
- Zero power returns an explicit zero-power status; no finite display floor is generated or fed to a model.
- Normalized PCM sample aggregation rejects empty buffers, non-finite samples, and values outside [-1, 1].
- A reference correction is derived only from the supplied pair: (C=L_{reference,SPL}-L_{reference,dBFS}).
- Profile validation checks schema, bounded identifiers, analysis tap/configuration, digital convention, route, transducer, channel map, measurement position, reference/instrument identity, validity interval, uncertainty metadata, and per-channel correction coverage.
- Runtime state that cannot be confirmed returns `validity_unconfirmed`.
- Forward and inverse per-channel/per-band conversion use only explicitly covered bands. No interpolation or extrapolation is performed.
- Non-finite conversions and Bark mean-square power outside the normalized PCM domain [0, 1] are rejected. The upper bound follows the full-scale mean-square reference and Parseval-consistent normalized PCM input.
- The calibration implementation is compiled with precise floating-point settings even though the wider DSP target uses fast-math options.
- `tests/psychoacoustic_calibration_tests.cpp` covers reference conventions, silence, invalid PCM, correction sign, forward/inverse arithmetic, channel/band isolation, coverage, stale and mismatched profiles, uncertainty gating, invalid metadata, and overflow.

## Deliberate limits

1. No real device, transducer, route, gain, or measurement-position state is discovered by this module. The caller must supply runtime evidence; if it cannot confirm required state, it must set `required_state_confirmed=false`.
2. No profile serialization, parser, signature, storage, or schema migration exists.
3. No physical calibration procedure or measured calibration preset is included. Test corrections are synthetic arithmetic fixtures only.
4. No frequency interpolation is implemented. A band is either explicitly covered with its own supplied correction or unavailable.
5. Uncertainty metadata is validated and compared against an explicit consumer-supplied acceptance limit with matching uncertainty semantics. A standard uncertainty is not silently compared with an expanded or bounded uncertainty. It is not propagated through the conversion and is not combined using RSS or another assumed rule.
6. No calibration uncertainty is attached to the returned SPL number yet; downstream use must not interpret the output as metrologically complete.
7. The API does not activate the Bosi–Goldberg level-dependent spreading candidate or modify any audio signal.
8. The API is a pure host-side operation and is not designed for audio-callback use.

## Validation boundaries

The unit suite establishes arithmetic and fail-closed behavior for supplied synthetic fixtures. It does not establish that any device has been calibrated, that a physical acoustic chain is stable, or that a psychoacoustic masking estimate matches human perception.

The next gates are independent profile serialization/provenance review, a defensible uncertainty propagation contract, route/gain state observability per platform, and external metrology. Immutable publication and callback interaction remain separate concurrency/realtime reviews.
