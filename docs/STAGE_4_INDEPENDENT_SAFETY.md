# Stage 4: independent output safety and headroom

## Safety is separate from creative limiting

The DSP pipeline now includes a final true-peak safety stage that is independent
of the user-facing creative limiter. It remains active when
`dsp_limiter_enable(engine, 0)` is used. The only intentional bypass is the
engine's full processing-bypass mode.

The safety ceiling is fixed at -1 dBFS. This conservative ceiling is not a
loudness target and is not user-adjustable through the creative limiter API.
The creative limiter can still apply its own threshold, knee, lookahead, and
personality; it can never disable the independent final safety stage.

## Detection and gain behaviour

After the creative limiter stage, the safety guard estimates the block's
inter-sample peak using four-phase cubic interpolation, across all channels.
If the estimate exceeds the safety ceiling, it applies immediate block gain
reduction before output. Recovery toward unity is smoothed over approximately
50 ms. The safety gain is shared across channels to preserve stereo balance.

The guard runs after adaptive EQ, bass enhancement, virtual bass, preamp,
DVC, and the optional creative limiter. Therefore the final combined signal is
checked rather than treating each enhancement as if it owned the entire
headroom budget.

This is a block-level, no-extra-latency safety stage. It is not a substitute
for a future oversampled lookahead true-peak limiter or hardware protection.
The cubic estimator is an approximation, and the fixed digital ceiling cannot
guarantee that a physical speaker will not distort or that acoustic SPL is safe.

## Telemetry

Two additive C getters expose:
- `dsp_safety_get_reduction_db`: current attenuation from the independent safety stage.
- `dsp_safety_get_true_peak_db`: peak-hold estimate measured immediately before
  the safety attenuation.

The existing creative-limiter meter remains separate, so the host can
distinguish safety intervention from creative limiter gain reduction.

## Track-level planning relationship

Stage 1's whole-track report continues to calculate required sample-peak
reduction against -1 dBFS even when the creative limiter is disabled. Stage 3's
adaptive EQ planner reserves that reduction and the safety margin before
authorising positive EQ gain. Stage 4 adds final live output protection for
the combined processing chain. Sample-peak analysis and block true-peak
estimation remain distinct metrics; neither alone guarantees physical-device
safety.

## Validation

`safety_guard_tests` verifies that an over-ceiling signal is attenuated with
the creative limiter disabled, that reduction releases smoothly, that the
pre-attenuation true-peak telemetry is published, and that clean signals are
not attenuated.
