# Stage 12 — adaptive EQ runtime transition safety

## Purpose

Stage 11 made track-driven 31-band plans available for explicit host approval.
Stage 12 makes the existing adaptive layer safe to update during playback:
coefficients are designed and published by the host/control thread, consumed as
a coherent snapshot at audio-block boundaries, and transitioned without an
abrupt coefficient or enable-state switch.

## Runtime behaviour

- Adaptive EQ gain validation and coefficient design happen off the audio thread.
- A versioned atomic mailbox publishes complete coefficient sets. The audio
  thread accepts only a stable, even generation; partial writes are ignored.
- The audio thread never takes the writer mutex, allocates memory, or designs
  filters.
- New plans crossfade between old and new filter paths over 25 ms by default.
  Hosts can choose 0–500 ms; zero requests immediate switching.
- Enabling and disabling the adaptive layer use the same wet/dry ramp.
- Updates arriving during a transition are coalesced; the latest coherent plan
  is picked up after the current transition completes.
- The manual user EQ bank is separate and unchanged.
- The limiter and independent final true-peak safety stage remain downstream.

## Host workflow

After explicit approval of a Stage 11 plan, call
`dsp_adaptive_eq_set_gains`, then `dsp_adaptive_eq_enable`. The gains setter
prepares a full bank on the control thread. Configure transition duration with
`dsp_adaptive_eq_set_transition_ms` if the default is unsuitable.

## Constraints

Use one host/control-thread producer for adaptive EQ plan updates and one audio
thread consumer, consistent with the engine processing contract. Do not call
these APIs from the audio callback. The transition smooths the adaptive layer;
it does not guarantee loudspeaker safety or replace clipping protection.

## Flutter host controls

The Dart `DspEngine` wrapper exposes `applyAdaptiveEqPlan` as the explicit
host approval/apply step, plus `setAdaptiveEqGains`, enable/disable controls,
and transition-duration configuration. These are host/control-thread methods;
do not call them from a render callback.
