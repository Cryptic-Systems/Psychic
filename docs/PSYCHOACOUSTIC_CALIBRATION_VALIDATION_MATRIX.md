# Psychoacoustic Calibration Validation Matrix

Status: validation contract. A pure host-side digital-level and explicit-profile conversion layer is implemented; profile parsing, device-state monitoring, runtime publication, and callback integration remain unimplemented.

Branch: research/psychoacoustic-foundation

## 1. Purpose and acceptance boundary

This matrix turns the acoustic calibration contract into independently testable requirements. The initial pure conversion/profile-validation subset is implemented and covered by psychoacoustic_calibration_tests; the remaining integration and metrology gates are still open.

The system must fail closed for SPL-dependent calculations. If calibration is absent, invalid, stale, incompatible, outside measured frequency coverage, or too uncertain, the affected result is unavailable / not_observable. It must never silently substitute dBFS, a generic device offset, or a partially calibrated value.

Three claims remain separate:

1. Digital arithmetic correctness: PCM and Bark power are converted to the declared digital level convention correctly.
2. Calibration mapping correctness: a supplied, valid calibration fixture maps the declared digital reference to its supplied acoustic reference.
3. Physical/perceptual validity: the calibration procedure accurately measures the real electroacoustic chain, and the resulting masking estimate predicts perception. Software tests alone cannot establish this claim.

## 2. Normative digital reference convention

The existing psychoacoustic foundation contract declares:

- normalized PCM samples with nominal full scale ±1.0;
- PCM RMS reference = 1.0;
- amplitude level L_amp,dBFS = 20 log10(x_rms / 1.0);
- Bark power is normalized digital mean-square power;
- power level L_power,dBFS = 10 log10(P / 1.0).

Consequently, a peak-1.0 full-scale sine has RMS 1/√2 and reads approximately -3.0103 dBFS RMS under this convention. A constant +1.0 signal has RMS 1.0 and reads 0 dBFS. This convention must not be silently changed to an AES17 full-scale-sine convention.

For zero power, the dB value is negative infinity mathematically; the API must instead return an explicit silence/zero-power status plus a documented finite display floor if a display value is needed. The floor must not be fed back into calibration or masking as real measured energy.

For a band with mean-square power P_b, the digital band level is 10 log10(P_b) dBFS power under the same reference. It is not amplitude dBFS. The implementation must preserve the distinction in type and field names.

## 3. Proposed test fixture vocabulary

Tests use synthetic metadata and numeric fixtures only. They are not evidence that any real device has been calibrated.

A valid fixture should declare:

- schema version and profile ID;
- exact analysis-tap and digital-reference convention;
- sample rate, FFT/window/hop configuration, Bark mapping version and power normalization;
- output route, transducer, channel mapping and declared gain state;
- measurement position;
- reference frequency/band, digital reference level and supplied acoustic SPL;
- per-channel and per-band coverage;
- uncertainty and validity interval;
- provenance fields and measurement-chain identifiers.

The fixture correction is derived only from its supplied reference pair:

C_channel,band = L_reference,SPL - L_reference,dBFS.

A fixture correction is a test input, not a recommended real-world calibration value or preset.

## 4. Test matrix

| ID | Area | Input / setup | Expected result | Failure prevented |
|---|---|---|---|---|
| DIG-01 | PCM RMS | constant zero | zero-power status; no finite SPL value | treating silence as a measured floor |
| DIG-02 | PCM RMS | constant +1.0 | RMS 1.0; amplitude 0 dBFS | incorrect amplitude normalization |
| DIG-03 | PCM RMS | peak-1.0 sine | RMS 1/√2; approximately -3.0103 dBFS | accidental AES17 convention substitution |
| DIG-04 | PCM RMS | scale a deterministic signal by 0.5 | RMS halves; amplitude level changes by -6.0206 dB | amplitude/power factor-of-two confusion |
| DIG-05 | Bark power | multiply all valid band powers by 0.25 | power level changes by -6.0206 dB | using 20 log10 on power |
| DIG-06 | Bark power | zero and negative powers | zero gets explicit status; negative rejected | log of invalid power |
| DIG-07 | Bark power | NaN / +Inf / -Inf | invalid input status; no finite SPL result | non-finite propagation |
| DIG-08 | Bark power | known Parseval-consistent spectrum | summed band power matches documented integrated digital power within tolerance | calibration applied to mis-normalized spectrum |
| DIG-09 | Band units | compare amplitude dBFS and power dBFS fields | distinct typed/labelled values; no implicit cast | unit aliasing |
| DIG-10 | Convention | profile declares different full-scale convention | reject incompatible analysis convention | using calibration under a different reference |
| CAL-01 | Reference correction | fixture has one digital/SPL reference pair | correction equals supplied SPL minus supplied dBFS | sign inversion |
| CAL-02 | Forward mapping | valid fixture, in-coverage band and channel | output SPL equals digital level plus fixture correction | wrong mapping arithmetic |
| CAL-03 | Inverse consistency | valid fixture and a test SPL value | inverse mapping returns original digital level within numeric tolerance | inconsistent forward/inverse conversion |
| CAL-04 | Channel isolation | left and right fixture corrections differ | each channel uses only its own correction | cross-channel calibration leakage |
| CAL-05 | Band isolation | adjacent bands have distinct corrections | each band uses its own correction | scalar correction silently used for frequency-dependent data |
| CAL-06 | Scalar coverage | scalar calibration declares only a limited reference band | covered bands may convert; uncovered bands unavailable | unsupported broadband extrapolation |
| CAL-07 | Interpolation | frequency-dependent calibration points bracket a band | use only documented interpolation rule and covered interval | unspecified or extrapolating interpolation |
| CAL-08 | No interpolation | requested band outside calibration range | unavailable / insufficient_frequency_coverage | edge extrapolation |
| CAL-09 | Partial coverage | some Bark bands covered, others not | per-band validity mask; valid bands remain independently usable | marking entire vector valid or invalid incorrectly |
| CAL-10 | Missing profile | no profile supplied | unavailable / not_observable | dBFS relabelled as dB SPL |
| CAL-11 | Invalid metadata | missing route, position, reference, units or provenance | reject profile | incomplete profile accepted |
| CAL-12 | Invalid numeric | NaN/Inf correction, uncertainty or reference | reject profile | poisoned conversion |
| CAL-13 | Overflow | extreme finite correction produces non-finite output | unavailable / invalid_measurement | emitting infinite SPL |
| CAL-14 | Staleness | profile past declared expiry | stale; no SPL result | expired calibration reused |
| CAL-15 | Future timestamp | profile creation/measurement timestamp implausibly future | reject or mark invalid_measurement | clock/data corruption |
| CAL-16 | Route mismatch | active endpoint differs from profile | incompatible_route | applying calibration to another device |
| CAL-17 | Transducer mismatch | transducer identity differs | incompatible_route | transferring headphone/speaker correction |
| CAL-18 | Channel mismatch | active channel map differs | incompatible_route | incorrect channel association |
| CAL-19 | Analysis mismatch | sample rate, Bark mapping, FFT/window normalization or tap differs | incompatible_analysis_config | conversion across incompatible analyzer configurations |
| CAL-20 | Gain mismatch | OS/app/hardware gain differs beyond declared tolerance | invalidate or unavailable | stale gain-dependent offset |
| CAL-21 | Unknown state | platform cannot verify a required gain/route field | validity_unconfirmed; no SPL result | assuming unobservable state is unchanged |
| CAL-22 | Mute/balance | mute or channel balance changes the calibrated path | invalidate affected channel/path | use after signal-path mutation |
| CAL-23 | Measurement position | declared position differs | incompatible_route or unavailable | treating SPL as position-independent |
| CAL-24 | Instrument provenance | instrument calibration expired or missing | reject or stale | trusting invalid metrology chain |
| CAL-25 | Uncertainty | propagated uncertainty exceeds consumer's declared maximum | uncertainty_exceeded | false precision |
| CAL-26 | Uncertainty propagation | combine reference and correction uncertainties under declared rule | output uncertainty matches independent calculation | dropping uncertainty |
| CAL-27 | Profile version | profile schema unsupported | reject profile | misreading future/unknown fields |
| CAL-28 | Atomicity | one malformed band entry in otherwise valid profile | reject entire profile or explicitly invalidate only that band per schema; never publish partially mutated state | mixed old/new calibration |
| CAL-29 | Snapshot consistency | update profile while worker reads snapshot | reader sees one complete immutable version | torn calibration state |
| CAL-30 | Reclamation | replace profile while readers retain old snapshot | old storage remains valid until all readers release | use-after-free |
| CAL-31 | Determinism | same profile/config/input repeated | identical status and numeric output within tolerance | hidden mutable state |
| CAL-32 | No raw audio | inspect calibration artifacts and telemetry | metadata only; no PCM/WAV/stem content | unintended audio retention |
| INT-01 | Masking boundary | SPL calibration unavailable | level-dependent SPL model not evaluated; digital-only diagnostics remain clearly labelled | dBFS fed into dB SPL equation |
| INT-02 | Masking boundary | only some masker bands calibrated | SPL-dependent output only for supported pairs/bands; unsupported results abstain | silently mixing SPL and digital levels |
| INT-03 | Masking boundary | calibration status becomes invalid | next published result carries invalid status; no stale SPL output treated as current | stale calibrated masking |
| RT-01 | Callback isolation | instrument callback-side processing | zero profile parsing, device queries, allocation, locks, I/O, logging or SPL conversion | calibration work entering real-time callback |
| RT-02 | Worker publication | profile update and analysis concurrent | bounded, lifetime-safe immutable snapshot handoff | blocking or unsafe publication |
| RT-03 | Audio invariance | calibration absent/present/invalid while observer enabled | audio output unchanged; calibration cannot alter processing | accidental audio-path influence |

## 5. Numerical test vectors

These vectors verify the declared digital convention and conversion arithmetic. They do not represent a real-world calibration.

| Signal / value | Expected |
|---|---:|
| constant PCM 0.0 | RMS 0; zero-power status |
| constant PCM +1.0 | RMS 1.0; 0 dBFS amplitude |
| peak-1.0 sine | RMS 0.70710678; -3.0103 dBFS amplitude |
| RMS 0.5 | -6.0206 dBFS amplitude |
| band power 1.0 | 0 dBFS power |
| band power 0.5 | -3.0103 dBFS power |
| band power 0.25 | -6.0206 dBFS power |

Example arithmetic fixture only: if a test fixture declares a reference band at -20 dBFS power and 74 dB SPL, its derived correction is +94 dB. A digital band level of -30 dBFS power then maps to 64 dB SPL for that fixture. The numbers test sign and arithmetic; they are not a recommended calibration, typical listening level, or device preset.

## 6. Uncertainty contract

The calibration profile must state uncertainty with a defined confidence/coverage interpretation and unit. A bare number such as 1.0 is insufficient.

The implementation must not combine uncertainty values without knowing their meaning. If independent standard uncertainties are justified, root-sum-square may be appropriate; if they are bounds, correlated terms, or expanded uncertainties with different coverage factors, another rule is required. The selected rule and assumptions must be explicit and independently tested.

At minimum, propagate:
- reference SPL measurement uncertainty;
- digital reference measurement/estimation uncertainty;
- calibration fit/interpolation uncertainty;
- any band mapping or correction uncertainty declared by the profile.

If uncertainty cannot be propagated defensibly, return uncertainty_exceeded or not_observable, not a falsely precise SPL estimate.

## 7. Profile validity state machine

Conceptual states:

- unavailable: no profile or no required data.
- valid: all required metadata and runtime conditions match, and uncertainty is acceptable.
- stale: validity period or metrology provenance has expired.
- incompatible_route: device, endpoint, transducer, channel mapping, gain or measurement position conflicts.
- incompatible_analysis_config: analysis tap, normalization, sample rate, window/FFT or Bark mapping conflicts.
- insufficient_frequency_coverage: requested band/pair is outside measured calibration coverage.
- invalid_measurement: malformed, non-finite, inconsistent or unsupported measurement metadata.
- validity_unconfirmed: a required runtime condition cannot be observed.
- uncertainty_exceeded: output uncertainty exceeds the consuming model's declared tolerance.

No transition may silently convert an invalid state to valid. Revalidation requires a new profile/version or a separately reviewed explicit state transition with provenance.

## 8. Test execution layers

1. Pure unit tests: digital level conversions, correction arithmetic, profile validation, per-channel/per-band coverage and uncertainty propagation. No device APIs.
2. Property tests: monotonicity with input level, forward/inverse consistency, no cross-channel leakage, invalid data never produces valid SPL.
3. Concurrency tests: immutable publication, version consistency, reader lifetime and reclamation.
4. Platform integration tests: route/gain observability and invalidation behaviour. A platform that cannot observe a required field must report validity unconfirmed.
5. Hardware metrology validation: external calibrated measurement equipment and a documented procedure. This cannot be replaced by CI.
6. Perceptual validation: separate listening/detection experiments after calibration is validated. No human perceptual claim follows from the preceding test layers.

CI can establish software behaviour against fixtures. CI cannot certify a physical output chain, measurement microphone, listening position, or human masking threshold.

## 9. Implementation gates

Do not implement runtime conversion until:

- The digital dBFS convention above is verified against existing analyzer and Bark aggregation tests.
- The calibration profile schema and validity state machine are reviewed and frozen.
- A precise uncertainty representation and propagation rule are selected.
- Supported platforms' route/gain observability is inventoried.
- Profile publication and reclamation strategy is proven safe.
- Unit and property tests in sections 4–7 are implemented.
- The calibration procedure has an independently reviewable metrology specification.

After implementation, keep SPL-dependent masking in shadow/diagnostic mode. Do not use it for automatic EQ, bass, gain, headroom, or spatial changes.

## 10. Explicit non-goals

- No actual SPL calibration or measurement is performed by this document.
- No assumed DAC, amplifier, headphone, speaker or microphone sensitivity.
- No automatic volume/device control.
- No raw audio retention or upload.
- No production audio-path integration.
- No Resonate/shared-platform changes.
- No merge from this research branch to main without explicit approval.
