# Four-Specialist Implementation Inventory

**Snapshot:** branch `research/psychoacoustic-foundation`, updated after Bass native PCM integration CI run `51054109877`  
**Purpose:** distinguish existing implementation from design documents before introducing shared contracts or training.

## Summary

The repository now has a common evidence contract, evidence packet coordinator, scene manifest, two-specialist shared-waveform smoke path, and a verified native Bass PCM analyzer/classifier test. This is meaningful integration progress, but it is not yet a four-specialist runtime or cooperative model.

| Specialist | Verified repository evidence | Current interpretation |
| --- | --- | --- |
| Bass | `src/core/bass_character_intelligence.h`, `src/core/track_scan_session.h`, PCM integration test and adapter | Existing classifier is exercised through its real host-side PCM scan path. The native fixture is not yet the same artifact used by the Python shared-scene runner. |
| Rhythm | `specialists/rhythm_percussion/features.py`, tests and shared evidence adapter | Initial mono-envelope diagnostic extractor; not a perceptual classifier or beat tracker. |
| Tonal | `specialists/tonal_harmonic/README.md`, test-side Bark tonality and harmonicity research | Diagnostic PSD work only; not a complete Tonal specialist or perceptual masking estimator. |
| Spatial | `specialists/spatial_production/` generator, measurements, audits and training workflows | Active research specialist; labels remain synthetic construction truth and DSP proxies, not human perceptual Gold. |

## Shared evidence and scene integration

The shared v1.0.0 evidence contract supports track, interval, frame and event time scopes; namespaced features; explicit validity, units, support, provenance and confidence status. The evidence exchange coordinator validates records, rejects mismatched analysis IDs and duplicate specialist submissions, and preserves specialist ownership. It does not fuse features, recalibrate confidence or promote proxies to labels.

The scene manifest binds a common scene/analysis identity to an exact audio SHA-256, sample rate, channel count, duration, split and declared specialist versions. It rejects paths and construction targets in the identity record. The scene exchange coordinator validates the manifest and evidence against the same analysis ID.

## Shared-waveform smoke integration

`specialists/shared/shared_scene_runner.py` renders one deterministic procedural stereo PCM16 WAV, hashes its exact bytes, sends a decoded mono downmix to Rhythm and the same WAV to Spatial, and exchanges their evidence against one scene manifest. The temporary audio is deleted; no WAV or raw audio is committed. Synthetic renderer settings are not passed to extractors as features.

This remains a two-specialist integration test. Bass and Tonal are reported as missing rather than represented by placeholders. There is no feature fusion, shared learning, perceptual validation or real-time processing.

## Bass native PCM integration checkpoint — verified 2026-12-22

The existing Bass classifier consumes `TrackAnalysisSummary`. The host-side `AdaptiveTrackScanSession::add_audio_block` is the genuine background-worker path from decoded interleaved PCM to that summary. The native test `tests/bass_shared_pcm_integration_tests.cpp` exercises that path and calls the existing `BassCharacterIntelligence::classify` implementation.

The fixture now runs for 10 seconds at 24 kHz in 100 ms stereo blocks, placing it safely beyond the classifier's 8-second minimum-duration boundary. It verifies a deterministic 60 Hz signal produces a sufficient-data DeepSubDominant diagnostic with finite bounded measurements, while a completed silent scan abstains. Classifier thresholds, categories and production behavior were not changed.

**Exact verification:** commit `dbbf2c8826af3695dcf0f1bdd62abb953e9017de`, CI run [`51054109877`](https://github.com/Cryptic-Systems/Psychic/actions/runs/51054109877). Linux and Windows build/tests, Android NDK, Flutter FFI and dataset-contract validation passed; macOS was skipped.

**Important limitation:** the Bass native test still uses its own deterministic PCM fixture. It does not yet consume the exact WAV produced by the Python shared-scene runner. Therefore Bass is not yet counted as a participant in the common-scene exchange.

## Next implementation gates

1. Add a narrow, host-only bridge so the Bass scan consumes the exact PCM16 WAV bytes emitted by the shared-scene runner. Preserve the existing analyzer and classifier; do not create a second Bass implementation or store audio in Git.
2. Test WAV format validation, chunked decoding, channel/sample-rate handling, malformed/truncated input and equivalence between block sizes.
3. Keep Tonal's PSD/window metadata gap explicit. Identify a canonical production PSD producer before creating a runtime adapter or promoting its extractor.
4. Extend matched-scene counterfactuals and independently score each specialist; never let construction truth leak into feature extraction.
5. Define typed cross-specialist evidence relations only after the measurements and semantics they connect have passed independent tests.
6. Evaluate any cooperative challenger against independent specialist baselines on held-out scenes, with selective risk, abstention and rollback gates.

## Guardrails

- This inventory is a code/document and CI evidence audit, not a perceptual quality score.
- Synthetic tests validate software mechanics and renderer-setting recovery only; they do not establish human perceptual truth.
- Gold remains human-reviewed. Synthetic construction truth and DSP proxies retain distinct provenance.
- No raw audio or generated WAV artifacts are committed.
- No production or Resonate behavior is changed by this inventory.
