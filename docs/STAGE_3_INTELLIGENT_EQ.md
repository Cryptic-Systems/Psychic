# Stage 3: intelligent 31-band EQ

## Architecture

Stage 3 adds a deterministic host-side adaptive EQ planner and a separate
adaptive processing bank in the DSP engine. The user's existing parametric EQ
bank remains independent and is processed first; Psychic's adaptive bank is
processed after it. Turning off or clearing the adaptive bank does not change
the user's EQ settings.

The planner emits exactly 31 gains aligned with the engine's existing centers
from 20 Hz through 20 kHz. It uses the eight whole-track spectral measurements
as log-frequency anchors, interpolating between them to produce a smooth
31-band target rather than treating eight measurements as eight EQ bands.

## Musical objectives

Supported priorities are Balanced, Maximum Bass, Maximum Mids, Maximum Treble,
Maximum Loudness, and Custom. They are priorities for the decision engine, not
hard-coded full graphic-EQ presets. The source's persistent spectral balance
contributes a gentle corrective term; the selected mode adds a modest
frequency-region preference. Custom mode accepts separate bass/mid/treble
weights.

The planner requires at least 0.5 spectral confidence. If the track analysis is
insufficient or malformed, it returns an invalid/no-op plan. It does not guess
missing spectral data.

## Device and calibration constraints

Output-device policy ceilings constrain enhancement. Unknown routes cannot
authorise positive adaptive gain. Phone/tablet/laptop profiles apply stronger
low-frequency restrictions than headphone profiles. These category policies
are not measured frequency response or safe sound-pressure limits.

Validated acoustic calibration contributes measured per-band correction,
scaled by calibration confidence. Invalid calibration is rejected as a whole.
A device name or category default is never treated as calibration.

## Unified headroom contract

The host supplies available headroom from the safety controller. The planner
reserves the requested safety margin and the track's required sample-peak
reduction before allocating positive EQ gain. The sum of positive 31-band gains
is capped conservatively by both the remaining headroom and the device's
adaptive-boost ceiling. Negative gains remain available when boost budget is
exhausted.

This is a planning constraint, not a replacement for oversampled true-peak
protection, output limiting, or the independent safety stage. The sample-peak
reduction estimate is not a true-peak guarantee.

## Processing API

The additive C API provides:
- `dsp_adaptive_eq_set_gains`: accepts exactly 31 finite gains in [-12, +12] dB.
- `dsp_adaptive_eq_enable`: enables/disables the independent adaptive bank.
- `dsp_adaptive_eq_is_enabled`: reports its state.

The gains are mapped to the engine's standard 31 centers. Existing
`dsp_eq_set_band`, `dsp_eq_set_bands`, and user EQ state are unchanged.
The adaptive bank defaults disabled. A host/control thread should complete
analysis and planning, stage the new gains, then enable or retain the layer.
The audio callback performs only the already-prepared biquad processing.

## Validation

`adaptive_eq_planner_tests` covers mode targeting, 31-band mapping, unknown
route fallback, calibration validation, confidence rejection, and headroom
allocation. `adaptive_eq_processing_tests` verifies that the adaptive layer
composes after the manual EQ, can be disabled without changing the manual
response, and rejects invalid gain arrays.
