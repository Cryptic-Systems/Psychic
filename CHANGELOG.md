# Changelog

## Unreleased
- Allow accepted calibrated bass-character model evidence to influence only the bounded bass-character restraint policy; retain heuristic fallback and existing shared-headroom/device safety authority.
- Bump native library/project version to 0.9.0 and Flutter FFI package to 0.6.0 for the extended autonomous request ABI.
- Bump native library/project version to 0.8.0 and Flutter FFI package to 0.5.0 for the additive model inference and scan-feature APIs.
- Add completed-scan feature extraction and Flutter assessment bridge; retain heuristic bass-character fallback whenever model confidence policy abstains.
- Add schema-v2 calibrated bass-character inference C ABI with validation and explicit abstention; host/control-thread only, deterministic heuristic remains fallback.


## [0.7.0] — Adaptive EQ control API
### Added
- Validated native API to atomically apply a complete 31-band adaptive EQ plan and enable the independent adaptive processing bank.
- Flutter FFI wrapper for automatic host orchestration of validated adaptive EQ plans.
- Combined native track-scan → plan → apply API; disabling automation clears and disables only the adaptive EQ bank.
- Distinct bounded bipolar contours for bass, mids, treble, loudness and custom modes, including meaningful relative shaping when boost headroom is exhausted.
- Regression tests proving listener bass/treble preferences alter generated plans and mode contours remain distinct at zero boost budget.
- Regression coverage for audible adaptive-layer application and rejection of invalid plans without disturbing the active state.

### Compatibility
- Additive C ABI change; existing manual EQ and adaptive EQ control APIs remain available.


## [Unreleased] — Adaptive Audio Control Engine
### Added
- Stage 9 deterministic host-side autonomous intelligence coordinator combining route-bound track analysis, listener preferences, calibration-aware adaptive EQ, bass policy, virtual-bass gating, and shared headroom allocation
- Cross-component regression coverage for route mismatch, incomplete scans, unknown devices, zero headroom, invalid preferences, and route-matched calibration
- Public C ABI for unified autonomous intelligence decisions and controlled publication to existing adaptive EQ, bass, virtual-bass, auto-preamp, and auto-gain controls
- Flutter FFI bindings and host-facing decide/apply methods for the combined autonomous intelligence pipeline
### Added
- Bounded predictive auto-bass trim on confident rising-level transitions, with smooth release and no positive-gain path
### Changed
- Autonomous bass target now uses bass-character evidence with conservative handling for transient-heavy or uncertain tracks; final boost remains subject to shared headroom allocation
### Added
- Evidence-limited whole-track bass-character report (deep-sub, upper-bass, transient-weighted, broad/balanced, or indeterminate) with confidence and explicit evidence; no unsupported instrument-identity claims
### Added
- Versioned 19-feature offline content vector for reproducible future model training and evaluation
### Added
- Fixed-memory host-side spectral-novelty and sustained-energy section-transition cue detector with confidence and cooldown
### Added
- Deterministic host-side autonomous bass target policy using measured track traits, output capability confidence, listener preference, and available headroom; recommendations remain separate from live DSP application
### Added
- Generation-safe Flutter deck coordinator for independent active/incoming track scans, automatic plan application, stale-track rejection, and route-change invalidation
- Automatic clearing of a deck's previous adaptive plan while its replacement track is being scanned; manual EQ remains independent
- Evidence-based output route classification using host form factor and route transport; Bluetooth names alone cannot imply car audio
- Adaptive runtime tail-state query so sample-format staging is skipped once the adaptive layer is fully dry, while disable fades still complete
- Conservative host-side adapter from completed track scans to the existing bass-energy / crest playback hints, with fail-closed validation and no fabricated true-peak or safe-bass data
- Analysis hints now use the existing atomic control mailbox and are applied at the next audio block boundary, avoiding direct host-thread writes to live limiter state
- Regression tests for completed/incomplete scans, malformed values, bounded hint mapping, and existing C API application
- Bounded host-side LRU cache for completed local track-analysis snapshots, keyed by stable media identity and host-supplied revision metadata
- Stale-report invalidation, explicit per-track invalidation, cache statistics, and capacity-based eviction tests
- Calibration regression coverage for advisory confidence thresholds, midpoint response, monotonicity, and malformed/non-finite profile rejection
- Fail-closed validation of track summary duration, metric ranges, and percentile ordering before classification
- Confidence-rated advisory whole-track traits for consistent loudness, dynamic range, bass prominence, sustained transient density, quiet level, and section variability
- Bounded crest-percentile and high-crest-duration statistics so transient-rich findings cannot be triggered by one isolated peak
- Explainable review recommendations kept separate from DSP controls and playback processing
- Rolling live track-state analysis with fast/slow loudness envelopes, loudness trend, rolling bass RMS, and bass prominence
- Content-aware virtual-bass decisions now use rolling bass energy rather than a peak-hold transient meter
- Transient-density-aware headroom budgeting that discounts isolated high-crest events while allowing recurring peaks to build sustained pressure
- Internal per-block decision telemetry for rolling fast/slow loudness, section trend, rolling bass energy, and adaptive subsystem reasons, requested/applied targets, shared headroom, loudness references, and limiter gain-reduction peak hold
- Bounded lock-free snapshot reads using lock-free scalar atomics; no callback logging, allocation, or event queue
- Deterministic section-transition validation for abrupt steps, gradual fades, steady-state recovery, and bass-only balance changes
- Generated 48 kHz signal scenarios for compressed-style modulation, sparse percussion, clipped/limited-style material, and programme-level fades
- Bounded offline whole-track profile statistics: integrated RMS, active loudness percentiles/range, peak/crest, bass prominence, silence ratio, and section-transition duration
- Host-side incremental track scan lifecycle with progress, cancellation, and decoded PCM ingestion

### Added
- Internal AACE coordination layer for shared headroom allocation and time-based adaptive control smoothing
- Separate pre-enhancement control RMS so auto-gain does not counteract automatic bass/preamp boosts
- Focused tests for rolling track-state trends, transient pressure, sustained-level gain-cut confidence, section-transition protection, headroom allocation, telemetry, and block-size-independent smoothing
- Full-engine regression verifying that gain cuts build after a loud section persists rather than immediately following a level transition
- Deterministic offline track-analysis tests and evaluator summary output
- Architecture and validation notes in `docs/ADAPTIVE_CONTROL_ENGINE.md`

### Changed
- Added a 3 s sustained-control-level confidence gate for auto-gain cuts, eased during detected section transitions; positive gain/headroom allocation is unchanged
- Reduced the default auto-gain maximum cut from 6 dB to 3 dB after expanded programme measurements showed sustained cut-ceiling behaviour on already-mastered material; applications can still explicitly request deeper cuts up to 24 dB
- Auto-gain headroom uses post-user-EQ peak and RMS with transient-density handling, rather than stale post-limiter telemetry
- Auto-bass, auto-preamp, virtual-bass, and auto-gain target transitions use elapsed-time smoothing

### Compatibility
- No public C ABI, Flutter package, or Resonate integration identifiers changed

## Unreleased — Stage 12 baseline model training pipeline

### Added
- Deterministic standard-library multinomial logistic-regression trainer for the first bass-character model baseline
- Train-only optimization, validation macro-F1 epoch selection, and one-time held-out test evaluation
- Model artifact containing feature/model schema versions, label mapping, weights, biases, dataset fingerprint, per-class metrics, and confusion matrix
- Synthetic regression tests proving deterministic training and rejecting missing evaluation classes

### Notes
- CI trains only on synthetic test fixtures. No production model is trained or claimed until an approved licensed dataset is supplied.
- Baseline accuracy is not a deployment claim; model quality, calibration, class coverage, and cross-domain performance must be measured on real held-out tracks.

## Unreleased — Stage 11 model-training data readiness

### Added
- Standard-library JSONL dataset validator for the versioned 19-feature contract and existing bass-character target taxonomy
- Provenance, licensing, label-confidence, finite feature-range, unique record ID, and track-group split-leakage checks
- Unit tests and a dedicated CI job for model dataset contract validation
- Model training readiness documentation defining dataset quality, evaluation, abstention, and deployment gates

### Notes
- No trained model or training dataset is claimed. Training begins after licensed, independently sourced, human-verified track labels and disjoint evaluation splits are available.
- Genre, production-style, and musical-section models require additional validated labels and richer features; the current whole-track vector does not establish those capabilities.

## Unreleased — Stage 10 autonomous deck lifecycle

### Added
- Unified per-deck autonomous intelligence lifecycle coordinator for independent active/incoming engines and whole-track scans
- Generation and route-identity validation to reject stale scan results after track replacement or output-route changes
- Re-planning from retained completed scans after preference, EQ mode, calibration, output profile, or headroom changes
- Safe autonomous-control reset C API and Flutter binding for track/route replacement; preserves manual EQ, user preamp, limiter configuration, and DVC
- Regression coverage verifying autonomous reset disables/clears Psychic-owned controls without changing the manual EQ bank

## [0.6.1] — 2026-11-24

### Branding
- Product / project renamed to **Psychic** (adaptive audio DSP engine)
- C ABI unchanged (`dsp_*`, `dsp_engine.h`, link targets `dsp_engine*`) for host compatibility
- Docs and banners updated; Resonate integration guide retitled

## [0.6.0] — 2026-11-20

### Full intelligent stack
- Shared headroom budget (`dsp_headroom_budget_set`) for bass / preamp / auto-gain
- Clip-aware auto-preamp (`dsp_auto_preamp_*`)
- Content-aware virtual bass (`dsp_auto_vb_*`)
- Crest-based limiter personality (`dsp_limiter_set_crest_hint`)
- `dsp_apply_analysis_hint` — feed offline scan into live engine
