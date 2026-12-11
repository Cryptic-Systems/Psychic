# Stage 10: host-facing offline track scan API

## Purpose

Stage 10 exposes the existing AdaptiveTrackScanSession lifecycle through
an additive C ABI so a host such as Resonate can run whole-track analysis without
depending on Psychic's internal C++ types.

The API does not open files, decode media, schedule workers, persist reports, or
touch playback settings. The host owns those responsibilities.

## Host workflow

1. Create a DspTrackScanSession on a host/background thread.
2. Call dsp_track_scan_begin with the expected duration in seconds, or zero
   when duration is unknown.
3. Decode the track with the host's existing decoder and feed interleaved float
   PCM through dsp_track_scan_add_audio_block. The call consumes the samples
   synchronously; Psychic does not retain PCM.
4. Poll dsp_track_scan_get_snapshot for state and progress from host/UI code.
5. Call dsp_track_scan_finalize after the complete track has been scanned.
   Only then is report_ready true and the advisory intelligence report valid.
6. Call dsp_track_scan_cancel when the host cancels a scan. A cancelled scan
   can expose partial measurements for diagnostics, but never publishes a
   completed intelligence report.
7. Destroy the session when no longer needed.

A completed or cancelled session can be reused by calling begin again.
A second producer must not feed blocks concurrently; the host should use one
background producer per session. Snapshot reads are synchronized and may run
concurrently with the producer.

## Input constraints

- Interleaved float PCM, 1–8 channels.
- Sample rates from 8 kHz through 384 kHz.
- Frames must be nonzero and the sample pointer must be valid.
- Non-finite PCM samples are treated as silence by the scanner.
- A host may alternatively feed precomputed full-band RMS, peak, bass RMS, and
  duration through dsp_track_scan_add_block. This path does not create
  spectral coverage, so it is not sufficient for the adaptive EQ planner.
- Transition values are 0=steady/unknown, 1=rising, and 2=falling. Confidence
  is clamped by the internal analyzer; use only validated host measurements.

## Report semantics

The snapshot contains:
- lifecycle state, expected/processed duration, progress, and report readiness;
- time-weighted integrated RMS, active/silence time, loudness percentiles/range,
  crest statistics, and rising/falling transition duration;
- sample peak and a cubic inter-sample peak estimate, each with required
  reduction against the current -1 dBFS planning reference;
- eight log-spaced spectral RMS/prominence bands and spectral coverage confidence;
- up to six confidence-rated descriptive findings and up to six review
  recommendations.

The eight spectral bands are broad source-characterization regions, not EQ
bands. The findings are advisory descriptions, not genre labels, trained
probabilities, or instructions to change DSP parameters. Recommendations are
review prompts and remain separate from playback controls. The scan's
inter-sample peak estimate is approximate and must not be treated as a
true-peak guarantee.

## Threading and real-time safety

Every dsp_track_scan_* function is host/background-only. The scan session
uses synchronization for producer/snapshot coordination; never call it from
dsp_process, an audio callback, or any latency-sensitive thread. The scanner
does not allocate per audio block or retain the decoded PCM. The API does not
change the real-time callback, processing pipeline, manual EQ, or limiter.

## Compatibility

All additions are new opaque types, fixed-layout report structs, and new
dsp_track_scan_* symbols. Existing C ABI symbols and public struct layouts
are unchanged. The Flutter package can bind these additive declarations
without changing the existing engine lifecycle or package identity.
