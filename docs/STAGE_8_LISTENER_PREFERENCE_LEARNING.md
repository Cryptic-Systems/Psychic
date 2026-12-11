# Stage 8 — Listener preference learning

## Scope
Stage 8 introduces a deterministic, host/control-thread learner driven only by
explicit listener feedback. Psychic does not infer taste from ordinary playback,
silence, automatic control movement, or manual EQ edits. The learned profile is
a small POD value so Resonate (or another host) can store and restore it.

The profile has bounded bass, midrange, treble, and loudness preferences
([-3,+3] dB), confidence, and an observation count. Updates use a slow EMA,
with a per-feedback step cap of 0.25 dB. Invalid or zero-confidence feedback is
rejected without changing state. Reset clears the complete profile.

## Context and persistence
The host owns context selection and persistence. It can keep separate profile
instances keyed by genre and output-device identity, then supply the matching
profile for the current playback context. Psychic does not write files, infer
device identity, or claim cross-session persistence by itself.

## Safety boundary
Preference values are requests, never headroom grants. The EQ planner applies
preference offsets to its candidate curve before its existing device limits,
track peak-reduction reserve, safety margin, and positive-gain budget scaling.
Cuts remain available when boost is unavailable. The loudness preference is
exposed as a desired auto-gain bias for host policy; it is not applied as raw
gain and must still pass the live shared headroom allocator and independent
true-peak safety stage.

Manual EQ remains independent. The learner never edits the manual EQ bank.
All operations are fixed-size and allocation-free; learning is not performed
inside the audio callback.

## Host integration
1. Maintain one ListenerPreferenceProfile per chosen context (for example,
   genre ID + output-device ID).
2. Submit ListenerPreferenceFeedback only after an explicit user action.
3. Persist the POD profile in the host and restore it with validation.
4. Supply the matching profile to AdaptiveEqRequest for the next adaptive EQ plan.
5. Treat loudness_db as a bounded desired bias input to host auto-gain policy,
   not as a direct DVC gain command.
6. Use the additive public C helpers `dsp_listener_preference_update`,
   `dsp_listener_preference_validate`, and
   `dsp_listener_preference_reset` to manage the POD profile without depending
   on Psychic's internal C++ headers.

The C helpers are pure host/control-thread operations and do not require a
DspEngine instance. They reject null pointers, non-finite/out-of-range values,
and zero-confidence feedback without partially changing the profile. They do
not persist data; the host serializes the profile fields it owns.

The existing C ABI remains compatible: these are additive symbols and structs.
The manual EQ API and audio callback behavior are unchanged.
