# Stage 7 — Crossfade reliability and crackling investigation

## Scope

Psychic processes each deck through its own DspEngine. It does not own the Resonate deck mixer or Android audio callback scheduler. Tests validate independent engine state and a deterministic equal-power mix model; they are not end-to-end device certification.

## Stress coverage

adaptive_eq_transition_tests now covers:

- Independent active/incoming engines with distinct adaptive EQ plans.
- Rapid plan replacement and enable/disable toggles while transitions may still be active.
- Variable and non-aligned block sizes from one frame through the configured maximum block.
- Equal-power overlap with finite-output, peak and sample-step checks.
- Format-boundary sample-rate changes, followed by continued processing.
- Engine reset and silent-input recovery after simulated route/track changes.

The stress test keeps both deck signals low enough that the crossfade itself does not mask a DSP discontinuity with clipping. Peak and sample-step thresholds are regression guards, not psychoacoustic guarantees.

## Runtime findings and protections

- Adaptive EQ plan publication uses bounded atomic scalar mailboxes; the audio thread snapshots a completed generation and crossfades coefficient paths.
- Each DspEngine owns independent adaptive EQ and filter state. The host must allocate one engine per simultaneously active deck.
- The virtual-bass speaker path no longer rebuilds its biquad filters for every intensity update. Coefficients are rebuilt only for a sample-rate or speaker-mode change; amount changes preserve recursive state.
- Format changes and resets are control/lifecycle operations. The host must serialize dsp_set_sample_rate, dsp_set_channels, and dsp_reset with the audio callback, and perform them at a stream boundary rather than concurrently with dsp_process.
- Do not run track scans, analysis, plan construction, or blocking orchestration from the real-time callback.

## What this does not prove

The simulated mixer does not include Resonate's actual crossfade scheduler, decoder queueing, Android AudioTrack/AAudio route transitions, Bluetooth resampling, or device-specific callback timing. It cannot establish whether crackling is caused by Psychic, the host mixer, decoder starvation, route renegotiation, or CPU scheduling. That requires instrumentation and playback tests in integrated Resonate.

Before integration, the host should log callback duration/overruns, underruns, route and sample-rate changes, per-deck engine identity, crossfade progress, and peak/headroom reduction. Compare Psychic enabled versus bypassed with the same source and route. Do not infer a root cause from the synthetic test alone.
