# Four-Specialist Implementation Inventory

**Snapshot:** branch `research/psychoacoustic-foundation`, commit `91ce86cd79957648114eb6673394daaa235a81bf`  
**Purpose:** distinguish existing implementation from design documents before introducing shared contracts or training.

## Summary

The repository already contains meaningful Bass and Spatial implementation, a diagnostic Tonal feature extractor, and Rhythm design/label-pilot material. These are not four equally mature specialists. The next work should close the implementation gap without duplicating existing code or treating research descriptors as validated perceptual models.

| Specialist | Verified repository evidence | Current interpretation |
| --- | --- | --- |
| Bass | `src/core/bass_character_intelligence.h`, `src/core/bass_character_model.h`, C API and tests, existing Bass workflows and data-contract docs | Existing specialist implementation. Preserve its taxonomy, model, data and evaluation independently. |
| Rhythm | `docs/RHYTHM_PERCUSSION_SPECIALIST.md`, `docs/RHYTHM_PERCUSSION_LABEL_PILOT.md` | Design and taxonomy-pilot stage. No dedicated Rhythm specialist implementation package or extractor was found in the repository tree at this snapshot. |
| Tonal | `tests/psychoacoustic_tonality_features.h/.cpp`, `tests/psychoacoustic_tonality_features_tests.cpp`, `docs/PSYCHOACOUSTIC_TONALITY_FEATURES_DESIGN.md` | A bounded diagnostic per-Bark-band PSD feature extractor exists in the research/test area. It is not a complete Tonal specialist, trained model or perceptual masking-strength estimator. |
| Spatial | `specialists/spatial_production/` synthetic generator, measurement/extraction, audits, tiered training, decision/evidence docs and workflows | Active research specialist. Current claims remain limited to synthetic renderer-setting recovery and engineering proxies; movement under mixed conditions remains unresolved. |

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
3. Rhythm needs a real implementation plan after the taxonomy pilot: define onset/periodicity/transient evidence, build deterministic fixtures, and validate features independently.
4. Spatial should expose only typed, supported evidence from its existing measurement pipeline; its current uncertain movement proxy must remain explicitly uncertain.
5. A shared evidence contract must accommodate both frame-local worker measurements (Tonal/Spatial/Rhythm) and track-level summaries (Bass) without forcing them into one time resolution or one feature vector.
6. Shared scene identity and provenance must distinguish construction truth from DSP-derived proxies and human-reviewed labels.

## Recommended next implementation order

1. Review the existing Tonal extractor and tests; identify any missing numerical/oracle tests before packaging it as a specialist component.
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
