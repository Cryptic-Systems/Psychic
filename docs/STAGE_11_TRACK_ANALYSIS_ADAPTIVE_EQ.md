# Stage 11 — completed track analysis to adaptive EQ planning

## Purpose

Stage 11 connects a finalized whole-track scan to Psychic's existing adaptive
31-band EQ planner through an additive host-facing C ABI. It creates a proposed
plan; it does not apply or enable EQ, change user bands, or modify engine state.

## Host workflow

1. Decode and scan a track with `DspTrackScanSession` on a worker thread.
2. Finalize the scan and retrieve its completed report.
3. Build `DspAdaptiveEqRequest` with the current output route, optional manual
   device selection, route-bound acoustic calibration, listener preferences,
   selected mode, and the headroom currently available to adaptive EQ.
4. Call `dsp_track_scan_build_adaptive_eq_plan` on a host/control thread.
5. Review the 31 returned center frequencies, gains, confidence, status flags,
   and boost budget. The host may present, edit, reject, or persist this proposal.
6. Only after explicit host/user approval, pass the selected 31 gains to
   `dsp_adaptive_eq_set_gains` and explicitly enable the adaptive layer.

## Autonomous deck lifecycle

The Flutter package also exposes `DspAdaptiveEqDeckCoordinator` for hosts
that want Psychic to own the scan-to-application step rather than present a
review proposal:

1. Create one coordinator for the current output route identity.
2. Register each active or incoming deck with `beginTrack(deckId, engine, request)`.
   Each deck must use its own `DspEngine` instance. Starting a new track clears
   only that engine's adaptive bank while scanning; manual EQ is preserved.
3. Feed decoded PCM to `addAudioBlock` from the host's background scan worker.
4. When the full track is scanned, call `finalizeAndApply(deckId, generation)`
   on a host/control thread. The generation returned by `beginTrack` prevents
   a late completion from applying after a deck has been replaced.
5. Use `reapply` after preference, mode, calibration, or headroom settings
   change. Use `updateRoute` when the output route identity changes; it
   invalidates all scans and clears each registered adaptive bank.
6. Call `cancelTrack` when a deck is unloaded and `dispose` when the
   coordinator is no longer needed.

The coordinator does not decode media or schedule worker threads. The host
still owns those duties and must not call scan or orchestration methods from
the real-time render callback. Incoming-deck preparation is independent of
the active deck; the host mixer remains responsible for crossfade gain law and
mix-bus headroom.

## Safety and semantics

- Only completed scans are accepted; partial, idle, or cancelled scans fail.
- Unknown or low-confidence output classification resolves to the conservative
  unknown-device profile, which authorizes no positive boost.
- Manual device selection overrides detection. Device ceilings are conservative
  policy limits, not measured speaker specifications or SPL guarantees.
- Calibration is accepted only when its measurements validate and its opaque
  route identity matches the active output route. Stale calibration is rejected.
- Sample-peak and true-peak reduction requirements are reserved before boosts.
  The planner also respects the device boost ceiling and safety margin.
- Listener preference values are bounded requests, not gain grants; malformed
  profiles are ignored and flagged.
- The planner's 31-band layer remains independent of the user's manual EQ.
  Cuts can still be proposed when positive boost budget is zero.
- This planning call is not real-time and must never run in the audio callback.
- It does not make physical speaker protection or SPL claims. Independent
  digital clipping/true-peak safety remains in the processing path.

## Compatibility

All additions are new C structs and one new `dsp_*` symbol. Existing symbols,
struct layouts, Flutter scan lifecycle, manual EQ APIs, and processing pipeline
are unchanged.
