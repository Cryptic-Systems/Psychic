# Four-Specialist Implementation Inventory

**Snapshot:** branch `research/psychoacoustic-foundation`, updated after the evidence-exchange prototype commits `9bac0a3` and `5830cd6`  
**Purpose:** distinguish existing implementation from design documents before introducing shared contracts or training.

## Summary

The repository already contains meaningful Bass and Spatial implementation, a diagnostic Tonal feature extractor, and Rhythm design/label-pilot material. These are not four equally mature specialists. The next work should close the implementation gap without duplicating existing code or treating research descriptors as validated perceptual models.

| Specialist | Verified repository evidence | Current interpretation |
| --- | --- | --- |
| Bass | `src/core/bass_character_intelligence.h`, `src/core/bass_character_model.h`, C API and tests, existing Bass workflows and data-contract docs | Existing specialist implementation. Preserve its taxonomy, model, data and evaluation independently. |
| Rhythm | `specialists/rhythm_percussion/features.py`, `tests/test_rhythm_percussion_features.py`, specialist README and taxonomy pilot | Initial mono-envelope diagnostic extractor and shared-evidence adapter exist. Synthetic mechanical tests cover periodic clicks, silence, support, gain scaling and an amplitude-modulation confound. Not a perceptual classifier or beat tracker. |
| Tonal | `specialists/tonal_harmonic/README.md`, `tests/psychoacoustic_tonality_features.h/.cpp`, `tests/psychoacoustic_tonality_features_tests.cpp`, harmonicity research tests | A specialist package scaffold now records the existing bounded diagnostic per-Bark-band PSD and harmonicity work. The extractor remains test-side, not a complete Tonal specialist, trained model or perceptual masking-strength estimator. |
| Spatial | `specialists/spatial_production/` synthetic generator, measurement/extraction, audits, tiered training, decision/evidence docs and workflows | Active research specialist. Current claims remain limited to synthetic renderer-setting recovery and engineering proxies; movement under mixed conditions remains unresolved. |

## Initial Rhythm implementation

The Rhythm package now contains a deterministic mono-envelope diagnostic extractor and a serializer into the shared evidence contract. It reports envelope-change onset density, envelope variability and broad autocorrelation periodicity with explicit support and abstention. It deliberately does not identify kick/snare, infer genre, or claim beat tracking. A smooth amplitude-modulated sustained tone is an adversarial example: periodic envelope rises can look rhythmic to this measurement. The implementation is offline/worker-only and synthetic tests are mechanical, not perceptual validation.

## Important existing Tonal implementation

The Tonal research extractor already defines:
- one-sided PSD input with explicit FFT/sample-rate geometry;
- per-Bark-band partial spectral flatness;
- local peak prominence and peak-energy concentration;
- support counts and explicit validity statuses;
- bounded, allocation-free extraction.

This is a useful seed for Tonal, but its own design document explicitly keeps it diagnostic-only. It must not be mistaken for a complete perceptual Tonal specialist or connected to masking-strength changes without independent validation.

## Important existing Spatial status

The Spatial branch has a large synthetic research pipeline, but its labels are renderer construction settings and DSP proxies, not human perceptual Gold. The current multi-source/magnitude-aware audit is research-only. On the preceding code commit `66b5760ff7b17e3737f608d12dc15252fbd41d68`, the main CI and Spatial Synthetic Gold/Silver Learning workflows completed successfully; the Spatial Multi-source Ambiguity Probe run was cancelled. The new roadmap documentation commit has its own CI run and must be checked separately.

## Integration implications

1. Do not create a second Tonal PSD extractor before reviewing and testing the existing one.
2. Do not create a new Bass pipeline or alter Bass labels to fit the shared architecture.
3. Rhythm has an initial diagnostic baseline; next improve its time-frequency/onset evidence, test counterfactual confounds and compare against the current envelope-only baseline.
4. Spatial should expose only typed, supported evidence from its existing measurement pipeline; its current uncertain movement proxy must remain explicitly uncertain.
5. A shared evidence contract must accommodate both frame-local worker measurements (Tonal/Spatial/Rhythm) and track-level summaries (Bass) without forcing them into one time resolution or one feature vector.
6. Shared scene identity and provenance must distinguish construction truth from DSP-derived proxies and human-reviewed labels.

## Recommended next implementation order

1. Review the existing Tonal extractor and tests; identify missing numerical/oracle tests before promoting it from test-side research code into a specialist-owned source module.
2. Design Rhythm's first deterministic, diagnostic feature contract and synthetic fixtures.
3. Define the cross-specialist evidence envelope around typed time scope, units, validity, provenance and uncertainty; keep specialist payloads namespaced.
4. Add schema/contract tests for missing, invalid, unsupported, conflicting and out-of-domain evidence.
5. Create matched-scene experiment manifests so Bass/Rhythm/Tonal/Spatial can evaluate the same source material while retaining distinct target semantics.
6. Run independent baselines first; only then test shared representations and evidence exchange.

## Guardrails

- This inventory is a code/document presence audit, not a runtime validation or quality score.
- No model or feature is promoted by appearing in the repository.
- No raw audio or generated WAV artifacts are committed.
- No production or Resonate behavior is changed by this inventory.


## Evidence exchange prototype — 2026-12-22

The shared package now contains `specialists/shared/evidence_exchange.py`. Its first coordinator operation, `assemble_exchange_packet`, validates specialist records against the v1.0.0 evidence contract, requires a common analysis ID, rejects duplicate specialist records, and returns an explicitly ordered packet with participating and missing specialists.

This is a deliberately conservative interoperability milestone, not cooperative inference:
- evidence remains owned and namespaced by its originating specialist;
- partial participation and missing specialists are explicit;
- the coordinator does not average or fuse measurements;
- it does not infer semantic agreement or contradiction from unrelated feature names;
- it does not recalibrate confidence, promote DSP proxies to labels, or override specialist abstention.

A focused test module covers four-specialist ordering, partial participation, mixed-analysis rejection, duplicate rejection, invalid evidence rejection and input immutability. CI for the exact commits must pass before this prototype is treated as verified.

### Integration maturity and next gates

The project has a common interchange contract and a first evidence-bundling operation. It does not yet have:
1. four equally mature specialists with validated, comparable measurements;
2. a canonical shared-scene manifest and synchronized feature timebase;
3. explicit cross-specialist semantic relation definitions (which evidence can support, qualify or challenge which other evidence);
4. calibrated specialist confidence and a conflict/abstention policy;
5. a cooperative challenger evaluation proving that exchange improves held-out outcomes over independent specialists;
6. rollback and drift-monitoring integration for any learned cooperative layer.

Next, establish shared-scene analysis identity/time alignment, then define a small number of typed evidence relations grounded in measured semantics. Only after those are independently tested should a coordinator produce hypotheses or a cooperative model be trained. Independent specialist baselines remain the control group.


## Shared-waveform smoke integration — 2026-12-22

The branch now includes `specialists/shared/shared_scene_runner.py`, a first executable integration path for two specialists. It:

1. Renders one deterministic procedural stereo PCM16 WAV using the existing Spatial synthetic generator.
2. Computes SHA-256 over the exact WAV bytes and derives a common scene/analysis identity.
3. Decodes a mono downmix from those same PCM bytes for the Rhythm extractor; the Spatial extractor reads the same WAV file.
4. Serializes Rhythm measurements and Spatial DSP proxies into the shared evidence contract.
5. Assembles both records against one scene manifest and reports absent specialists explicitly.
6. Deletes the temporary audio and sidecar when the run exits; no WAV or raw audio is retained in the repository.

The smoke test checks deterministic byte identity for a fixed seed, common-scene exchange, explicit missing-specialist reporting, and ephemeral artifact handling.

**This is a two-specialist integration test, not a four-specialist runtime.** Bass currently consumes the existing C++ `TrackAnalysisSummary` interface; this runner does not manufacture that summary or bypass its actual analyzer. Tonal's current extractor remains test-side and has no approved runtime waveform adapter. They are honestly reported as missing rather than represented by placeholders. The synthetic renderer's construction settings are not passed into either extractor or evidence record.

The smoke runner does not perform feature fusion, shared learning, perceptual validation, or real-time processing. Its purpose is to prove that two independent analysis paths can consume one exact identified artifact and exchange provenance-preserving evidence.

### Stage 2 next gates

1. Verify the runner and integration tests in the exact cross-platform CI run.
2. Expose Bass through its genuine track-analysis pipeline so the same waveform can be scanned by the existing Bass analyzer; do not create a parallel Bass implementation.
3. Define a safe, testable runtime boundary for the existing Tonal diagnostic extractor, including the unresolved PSD/window metadata contract.
4. Add counterfactual shared-scene families and ensure independent specialist outputs remain independently scored.
5. Only then introduce typed evidence relationships and evaluate whether cooperation improves held-out selective performance over independent baselines.


### Bass native PCM-path integration checkpoint — 2026-12-22

The existing Bass classifier consumes `TrackAnalysisSummary`, not raw PCM. The existing host-side `AdaptiveTrackScanSession::add_audio_block` already provides the correct worker-thread path from decoded interleaved PCM to that summary. A new native test, `tests/bass_shared_pcm_integration_tests.cpp`, now exercises this real path:

- feeds an 8-second deterministic stereo 60 Hz synthetic signal in 100 ms PCM blocks;
- finalizes the existing scan session;
- passes its actual `TrackAnalysisSummary` to `BassCharacterIntelligence::classify`;
- checks the expected deep-sub-dominant diagnostic and finite bounded report;
- verifies a completed silent scan abstains instead of manufacturing Bass evidence.

This does not alter Bass classifier thresholds, categories, training, or production audio processing. It is a native integration test of the pre-existing host-side analyzer/classifier chain.

**Important distinction:** this Bass PCM test currently uses its own deterministic native fixture. It does not yet consume the exact WAV produced by the Python shared-scene runner. A cross-language artifact bridge is still required before Bass can be counted as a participant in that runner's common-scene exchange. CI must pass on the exact commit before the native integration checkpoint is called verified.
