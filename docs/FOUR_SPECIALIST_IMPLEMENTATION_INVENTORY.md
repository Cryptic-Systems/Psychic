# Four-Specialist Implementation Inventory

**Snapshot:** branch `research/psychoacoustic-foundation`, updated after shared-WAV Bass bridge CI run `51060055208`  
**Purpose:** distinguish existing implementation from design documents before introducing shared contracts or training.

## Summary

The repository now has a common evidence contract, evidence packet coordinator, scene manifest, shared-waveform integration for Rhythm and Spatial, and a host-only bridge that feeds the exact shared WAV into the existing Bass analyzer/classifier. Tonal remains diagnostic-only and is the remaining specialist not yet participating in the common-scene exchange. This is meaningful integration progress, but it is not yet a four-specialist runtime or cooperative model.

| Specialist | Verified repository evidence | Current interpretation |
| --- | --- | --- |
| Bass | `src/core/bass_character_intelligence.h`, `src/core/track_scan_session.h`, PCM integration test, WAV bridge and shared evidence adapter | Existing classifier is exercised through its real host-side PCM scan path and can consume the exact ephemeral shared-scene WAV. |
| Rhythm | `specialists/rhythm_percussion/features.py`, tests and shared evidence adapter | Initial mono-envelope diagnostic extractor; not a perceptual classifier or beat tracker. |
| Tonal | `specialists/tonal_harmonic/README.md`, test-side Bark tonality and harmonicity research | Diagnostic PSD work only; not a complete Tonal specialist or perceptual masking estimator. |
| Spatial | `specialists/spatial_production/` generator, measurements, audits and training workflows | Active research specialist; labels remain synthetic construction truth and DSP proxies, not human perceptual Gold. |

## Shared evidence and scene integration

The shared v1.0.0 evidence contract supports track, interval, frame and event time scopes; namespaced features; explicit validity, units, support, provenance and confidence status. The evidence exchange coordinator validates records, rejects mismatched analysis IDs and duplicate specialist submissions, and preserves specialist ownership. It does not fuse features, recalibrate confidence or promote proxies to labels.

The scene manifest binds a common scene/analysis identity to an exact audio SHA-256, sample rate, channel count, duration, split and declared specialist versions. It rejects paths and construction targets in the identity record. The scene exchange coordinator validates the manifest and evidence against the same analysis ID.

## Shared-waveform integration

`specialists/shared/shared_scene_runner.py` renders one deterministic procedural stereo PCM16 WAV, hashes its exact bytes, sends a decoded mono downmix to Rhythm and the same WAV to Spatial, and exchanges their evidence against one scene manifest. A host-only C++ bridge can now read that same ephemeral WAV, decode PCM16 in bounded blocks, feed the existing `AdaptiveTrackScanSession`, call the existing `BassCharacterIntelligence::classify`, and serialize the resulting measurements for the Bass evidence adapter.

The bridge validates RIFF/WAVE structure, PCM format, bit depth, channels, sample rate, block alignment, data length and chunk bounds. It is a test/host integration utility, not a production API or real-time callback. The WAV is held in a temporary directory and deleted after the run; no WAV or raw audio is committed. Synthetic renderer settings are not passed to extractors as features.

With the bridge enabled, the common-scene exchange now includes Bass, Rhythm and Spatial; Tonal is explicitly reported as missing. Bass participation means the classifier was invoked on the same audio bytes, not that its output is perceptually validated or necessarily sufficient for every scene. There is no feature fusion, shared learning, perceptual validation or real-time processing.

## Bass native PCM integration checkpoint

The existing Bass classifier consumes `TrackAnalysisSummary`. The host-side `AdaptiveTrackScanSession::add_audio_block` is the genuine background-worker path from decoded interleaved PCM to that summary. The native test `tests/bass_shared_pcm_integration_tests.cpp` exercises that path and calls the existing classifier.

The independent native fixture runs for 10 seconds at 24 kHz in 100 ms stereo blocks, placing it safely beyond the classifier's 8-second minimum-duration boundary. It verifies a deterministic 60 Hz signal produces a sufficient-data DeepSubDominant diagnostic with finite bounded measurements, while a completed silent scan abstains. Classifier thresholds, categories and production behavior were not changed.

## Shared-WAV Bass bridge checkpoint — verified 2026-12-22

The CTest integration `shared_scene_bass_bridge_integration` invokes the Python shared-scene runner with the compiled bridge path. The integration test verifies that Bass, Rhythm and Spatial participate in one scene exchange, Tonal is explicitly missing, the evidence packet contains three records, fusion remains disabled, construction truth is not used as features, and the temporary audio is not retained.

**Exact verification:** bridge fix commit `c694c74`, CI run [`51060055208`](https://github.com/Cryptic-Systems/Psychic/actions/runs/51060055208). Linux and Windows build/unit tests, Android NDK, Flutter FFI and dataset-contract validation passed; macOS was skipped.

## Tonal readiness and next implementation gates

Tonal's current Bark tonality extractor and harmonicity components remain test-side research. Existing experiments characterize FFT/window leakage, fixed-bin versus fixed-Hz peak references, close-partial resolution, matched-energy narrow-band noise, and rendered two-tone prominence. These are controlled synthetic diagnostics, not perceptual masking measurements.

A critical metadata gap remains: there is no identified canonical production PSD producer in `src/`, and the current Tonality PSD view does not identify window, hop, normalization or PSD-contract version. Therefore a runtime adapter would risk attaching evidence to measurements whose spectral semantics are underspecified. Do not invent metadata or promote the extractor.

1. Identify or define the canonical PSD producer and its window/normalization/hop metadata contract before Tonal runtime integration.
2. Continue adversarial rendered counterfactuals for phases, off-bin frequencies, band edges, matched-bandwidth noise and sample-rate/window changes.
3. Establish a versioned Tonal measurement/evidence adapter only after its input semantics and support rules are explicit.
4. Extend matched-scene counterfactuals and independently score each specialist; never let construction truth leak into feature extraction.
5. Define typed cross-specialist evidence relations only after the measurements and semantics they connect have passed independent tests.
6. Evaluate any cooperative challenger against independent specialist baselines on held-out scenes, with selective risk, abstention and rollback gates.

## Guardrails

- This inventory is a code/document and CI evidence audit, not a perceptual quality score.
- Synthetic tests validate software mechanics and renderer-setting recovery only; they do not establish human perceptual truth.
- Gold remains human-reviewed. Synthetic construction truth and DSP proxies retain distinct provenance.
- No raw audio or generated WAV artifacts are committed.
- No production or Resonate behavior is changed by this inventory.
