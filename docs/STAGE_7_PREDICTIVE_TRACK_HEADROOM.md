# Stage 7 — predictive track headroom

## Analysis confidence
- Whole-track scan summaries now distinguish PCM-derived cubic inter-sample estimates from sample-peak fallback.
- PCM-derived true-peak estimates carry an explicit 0.80 confidence marker, reflecting that the current four-phase cubic interpolation is an approximation rather than a standards-certified oversampled meter.
- Measurement-only summaries retain confidence zero for true peak; their directly measured sample-peak reduction remains usable.

## Playback hand-off
- The completed-scan adapter calculates a predictive reduction requirement as the greater of the measured sample-peak reduction and the confidence-weighted true-peak reduction.
- The adapter forwards that requirement to the live engine through the new additive `dsp_apply_track_headroom_hint` API.
- The hint is delivered through the existing lock-free control mailbox and applied at the next audio block. No track scan or analysis runs in the callback.
- The host must explicitly clear the hint with `dsp_apply_track_headroom_hint(engine, 0, 0)` when changing tracks or disabling predictive analysis.

## Live control
- The adaptive controller subtracts the confidence-weighted track requirement from available positive-gain headroom before allocating boosts across adaptive EQ, bass, preamp and auto-gain.
- Live transient-density handling and block peak analysis remain active; the track hint is an additional conservative reserve, not a replacement for real-time protection.
- The independent final safety guard remains the last digital protection stage.

## Validation
- Scanner tests verify PCM-derived confidence.
- Playback adapter tests verify the combined reduction hand-off and reject malformed values.
- Controller tests verify a 3 dB predicted reduction at 0.80 confidence removes 2.4 dB from the positive-gain pool.
- Tests cover explicit clearing of stale track hints.
