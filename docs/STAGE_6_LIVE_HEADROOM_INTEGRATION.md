# Stage 6 — live four-consumer headroom integration

## Runtime integration
- The real-time adaptive controller now uses the same fixed-size weighted allocator introduced in Stage 5.
- Every live block allocates one positive-gain pool across auto-bass, auto-preamp, auto-gain and adaptive EQ. Each consumer's request is capped before distribution; unused shares are redistributed.
- Existing transient-density tracking, headroom attack/release smoothing, safety margin and limiter-independent final safety guard remain in place.
- Negative gain corrections and cuts are not artificially restricted by the positive-boost pool.
- No heap allocation, locks, or callbacks were added to the audio path.

## Adaptive EQ hand-off
- The engine publishes the current adaptive-EQ grant in the existing atomic decision snapshot.
- New additive API `dsp_adaptive_eq_get_headroom_budget_db` lets the host retrieve that grant.
- The host should use this value as the adaptive EQ planner's available positive-gain budget before staging the next 31-band plan. The DSP engine does not silently rewrite user-supplied adaptive EQ gains.
- New additive API `dsp_headroom_budget_set_extended` configures all four consumer weights. The legacy three-weight setter/getter remain unchanged and source/ABI compatible.

## Defaults and behavior
- Default weights are bass 0.50, preamp 0.20, auto-gain 0.30 and adaptive EQ 0.15; the allocator normalizes them.
- Requested positive gains are bounded by the corresponding configured targets/maxima and the EQ planner request cap.
- The allocation is computed from the controller's smoothed live headroom after its existing peak and transient reserves. Those reserves are not deducted twice.

## Validation
- Controller tests verify the four grants cannot exceed the one shared pool and each grant respects its requested cap.
- Processing tests verify the engine publishes a nonzero adaptive-EQ grant through the additive C API after a live process block.
- Existing three-way tests remain to protect legacy allocation behavior.
