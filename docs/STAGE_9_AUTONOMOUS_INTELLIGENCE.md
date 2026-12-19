# Stage 9 — Autonomous intelligence decision aggregation

The AutonomousIntelligenceCoordinator is a deterministic host/control-thread aggregator. It combines a completed track-scan snapshot, a route-bound OutputDeviceProfile, listener preferences, adaptive EQ planning, autonomous bass policy, harmonic virtual-bass gating, and shared headroom into one bounded decision.

## Decision sequence

1. Reject incomplete scans, zero route identities, route/profile identity mismatches, malformed headroom, invalid preferences, and non-finite policy inputs. Merge the scan's measured peak-reduction requirement with any stricter host-supplied reserve before allocating the shared pool.
2. Derive the bass target from whole-track traits, output capability/confidence, listener bass preference, bass character, and available headroom.
3. Optionally reserve a separate 1 dB headroom allowance for eligible harmonic virtual bass. Virtual bass remains gated by supported small-speaker profiles, confident deep-sub-dominant source evidence, and explicit automation enablement.
4. Allocate the remaining positive-gain pool across adaptive EQ, bass enhancement, auto-preamp, and auto-gain using the existing weighted allocator.
5. Plan adaptive EQ using exactly the allocator's EQ grant. Peak-reduction and safety reserves are not deducted twice. The allocator may reserve a stricter host peak requirement, but only the scan-measured requirement is reconstructed for the EQ planner's own internal deduction, so the extra host reserve cannot leak back into positive EQ budget. Measured calibration is consumed only when its route identity matches the current route.
6. Return the plan and bounded targets to the host. The coordinator does not mutate an engine or touch the audio callback.

## Real-time and integration contract

Call decide on a host/control thread after a scan is complete and whenever route, listener preference, calibration, EQ mode, or headroom inputs materially change. The result is a snapshot, not an audio-thread command. The host must publish/apply it using existing bounded engine control APIs and serialize route/sample-rate/reset changes with stream lifecycle. Do not run scanning, route classification, this coordinator, or model inference inside dsp_process.

The coordinator keeps manual EQ independent. Unknown or low-confidence (below 0.5) output profiles are treated as unknown for positive device-specific enhancement, with zero bass and adaptive-EQ boost ceilings; cuts remain available. Stale route-bound calibration is ignored by the existing planner and surfaced in decision status.

The 1 dB virtual-bass reservation is reported separately from the linear allocator's four consumer grants. The host must preserve that reservation in output/headroom telemetry when enabling the harmonic generator; it must not interpret the reservation as measured speaker capability.

## Stage 10 — autonomous deck lifecycle

Flutter now exposes `DspAutonomousIntelligenceDeckCoordinator`, which owns
one scan session and one independent `DspEngine` per active/incoming deck.
The host feeds decoded PCM away from the real-time callback, then finalizes
the scan and publishes the unified decision on a host/control thread.
Generation tokens reject results for replaced tracks; route identity is
validated against both the request and output-device profile. Route changes
cancel pending scans, dispose sessions, and invalidate all deck work.
Completed scans can be re-planned after listener preferences, EQ mode,
calibration, output profile, or headroom inputs change without rescanning.

A new `dsp_reset_autonomous_intelligence_controls` C API and Flutter wrapper
clear Psychic-owned adaptive EQ, auto-bass, virtual bass, auto-preamp,
auto-gain, and track peak-reserve hint before a replacement scan is started.
The reset does not modify manual EQ, user preamp, limiter configuration, or
DVC. Changes are published through existing control APIs and remain subject
to their normal smoothing/transition behavior; publication is sequential,
not transactional. All lifecycle methods are control-thread operations.

The coordinator rejects sharing one engine instance across simultaneous
decks. The host still owns decoder scheduling, real platform route metadata,
microphone/sweep capture and calibration persistence. The portable Android
route adapter and physical-device validation remain outside this repository;
this stage does not claim to fix phone/car classification end-to-end.

## Scope and limitations

This stage provides a coherent host-side decision contract, not a complete autonomous application lifecycle. The host still owns Android route metadata acquisition, microphone/sweep capture, persistence, worker scheduling, and publishing decisions to live engines. The portable route classifier does not by itself fix incorrect Android route evidence. No trained genre/section model is introduced, and section cues remain structural transition evidence rather than verse/chorus/drop labels.


## Public C ABI and Flutter host bridge

The public C ABI now exposes:

- `dsp_autonomous_intelligence_decide`: consumes a completed opaque scan session plus a route profile, optional route-bound acoustic calibration, listener preferences, headroom demands/weights, and feature enablement. It returns the combined EQ/bass/virtual-bass/headroom decision without mutating an engine.
- `dsp_apply_autonomous_intelligence_decision`: validates the decision and publishes its adaptive EQ plan, granted bass target, virtual-bass target, auto-preamp grant, and auto-gain boost ceiling through the existing engine control APIs. It leaves the manual EQ bank untouched.

Flutter's `DspTrackScanSession` exposes `decideAutonomousIntelligence` and `decideAndApplyAutonomousIntelligence`. The former is policy-only; the latter applies the returned decision to a supplied `DspEngine`. Both must be called on a host/control thread after the scan completes. The host remains responsible for route changes, invalidating stale scan work, and selecting the actual live headroom inputs.

Headroom grant order in the C and Dart contracts is fixed: adaptive EQ, bass enhancement, auto-preamp, auto-gain. Treat these indices as ABI and do not reorder them without an ABI/schema change.

The C ABI application helper sends targets through existing engine control functions. Those functions stage changes for the next processing block where supported; the helper itself must never be called from the audio callback. As with existing control APIs, publication across multiple independent controls is sequential rather than a transactional all-or-nothing engine commit. Hosts should apply a single decision from one control thread and avoid racing it with route/track lifecycle changes.

The new public C ABI test creates a real completed scan, resolves a phone-speaker route, computes a combined decision, applies it to an engine, verifies the manual EQ bank remains intact, and verifies stale route identities fail closed.
