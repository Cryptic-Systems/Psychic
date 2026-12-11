# Stage 9 — Measurement-based acoustic calibration

## Goal

Stage 9 turns the Stage 2 calibration transport fields into a deterministic
measurement-to-profile workflow. Psychic consumes measured response snapshots;
it does not own microphone capture, sweep playback, operating-system routing,
or microphone calibration. Those remain host responsibilities (for example,
Resonate's calibration UI and audio I/O layer).

## Measurement contract

The host performs a repeatable measurement sweep and supplies eight band-level
measurements aligned with the track scanner's centers (50 Hz through 6.4 kHz),
plus a confidence value. Measurements and target values must use the same
calibrated relative response reference. Microphone frequency-response correction
and any absolute SPL calibration are host-side responsibilities; Psychic does
not claim SPL accuracy or infer it from a microphone name.

At least three independent sweeps are required. Up to sixteen sweeps are
accepted in one fixed-size session. Each sweep is validated completely before
it is accepted, so malformed values cannot partially modify session state.
Finalization uses a per-band median to resist a single anomalous sweep and the
median absolute deviation to estimate repeatability. Low-confidence or
inconsistent sessions fail without modifying the caller's output profile.

The resulting `DeviceAcousticCalibration` carries eight bounded corrections,
measurement count, confidence, and the host-provided opaque route identity.
Finalization requires a nonzero route identity. The host must use a stable
identity for the selected output route (not a display name); a route change
must produce a different identity. Corrections are limited to ±6 dB in this
stage (stricter than the existing ±12 dB transport validator). Existing device
intelligence and adaptive EQ validation remain the final acceptance boundary.

A calibration is applied only when its nonzero route identity exactly matches
the currently selected output route identity. Missing identities, route
mismatches, malformed values, and stale profiles are rejected as a whole and
reported through the existing calibration-rejected planner status. A profile
from one headphone, speaker, DAC, or Bluetooth route can therefore never be
silently reused on another route. The host owns identity generation and
invalidation; Psychic does not persist or infer route identities.

## Safety and real-time boundaries

- Calibration is host/control-thread work; no microphone access, file access,
  allocation, locking, or measurement analysis is added to `dsp_process`.
- Calibration corrects relative response only; it is not a safe-SPL limiter,
  room-mode model, hearing-safety guarantee, or speaker excursion model.
- Unknown output routes remain conservative. Calibration does not identify a
  device or raise the device's configured enhancement ceilings.
- The adaptive EQ planner still applies measured correction before the shared
  headroom, peak reserve, safety margin, and device boost limits.
- Manual EQ, the C ABI, Flutter package name, native library name, and backend
  lifecycle remain unchanged.

## Host workflow

1. Ask the user to select the output route or confirm the detected route.
2. Capture several repeatable sweeps with a supported measurement microphone.
3. Apply microphone correction and normalize measurements to the chosen target
   response in the host.
4. Feed each eight-band response and its quality confidence to
   `AcousticCalibrationSession::add_measurement`.
5. Finalize only after at least three consistent measurements.
6. Store the resulting POD profile in the host, keyed by output-route identity,
   and pass it through the existing `OutputDeviceRequest::calibration` field.
7. On route change, microphone change, or failed verification, invalidate or
   repeat calibration rather than silently reusing stale measurements.

## Validation

`acoustic_calibration_tests` covers minimum sweep count, robust median
aggregation, bounded corrections, malformed-input atomicity, inconsistent
measurement rejection, invalid targets, and session reset. Existing output
device and adaptive EQ tests continue to verify that accepted calibration is
validated and remains subordinate to the existing safety/headroom limits.
