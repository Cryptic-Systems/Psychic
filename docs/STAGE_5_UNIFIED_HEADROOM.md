# Stage 5 — whole-track true peak and shared headroom

## Whole-track analysis
- Incremental PCM scans now maintain a three-sample history per channel and evaluate four-point Catmull-Rom inter-sample estimates at quarter-sample phases.
- The history survives decoder block boundaries and is reset when sample rate or channel count changes.
- No PCM is retained; work remains in the host/background scan path, never in the real-time callback.
- Track reports expose sample peak, estimated true peak, each required reduction against the fixed -1 dBFS ceiling, and the larger combined output reduction.
- Callers that submit only precomputed RMS/sample-peak measurements remain supported. Their true-peak estimate conservatively falls back to sample peak until they supply PCM-derived measurements.

## Shared enhancement budget
- `UnifiedHeadroomAllocator` reserves required peak reduction and safety margin before distributing the remaining positive-gain pool.
- It supports separate weighted demands for adaptive EQ, bass enhancement, auto-preamp and auto-gain. Unused shares are redistributed, while no consumer can exceed its request or the shared pool.
- The adaptive EQ planner now reserves the greater of sample-peak and true-peak reduction before allowing positive EQ gain.
- The allocator is a host/control-thread policy primitive. The existing real-time adaptive controller remains responsible for its established bass/preamp/auto-gain servo shares; a host orchestrator should pass the allocator's adaptive-EQ grant as `available_headroom_db` when requesting an EQ plan.

## Limits
- The whole-track estimator is a four-point cubic interpolation approximation sampled at four interior phases, not a standards-certified 4x/8x oversampled true-peak meter.
- The last interval of a stream has no future sample for cubic interpolation; its sample peak remains included as a conservative boundary fallback.
- This scan estimate does not replace the independent live safety guard or a future lookahead oversampled limiter.
- A digital -1 dBFS ceiling does not establish safe acoustic output for a physical speaker.

## Validation
- Regression tests cover the PCM scan summary, monotonic safety reduction, true-peak reservation in EQ planning, and weighted/capped shared allocation.
- CI is expected to validate Linux, Windows, macOS and Android NDK on the stacked pull request.
