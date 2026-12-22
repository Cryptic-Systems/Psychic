# Four-Specialist Implementation Inventory

**Snapshot:** branch `research/psychoacoustic-foundation`, updated after four-specialist shared-WAV CI validation  
**Purpose:** distinguish existing implementation from design documents before introducing shared contracts or training.

## Summary

The repository has a common evidence contract, evidence packet coordinator, scene manifest, shared-waveform integration for Rhythm and Spatial, a host-only bridge that feeds the exact shared WAV into the existing Bass analyzer/classifier, and a second host-only bridge that runs the existing test-side Bark Tonality extractor on a declared research PSD. The shared-scene runner now has a four-specialist diagnostic path. Tonal's path is explicitly a research DSP proxy, not a canonical production PSD pipeline or perceptual estimator. The four specialists exchange independently owned records; there is still no feature fusion, cooperative model or production four-specialist runtime.

| Specialist | Verified repository evidence | Current interpretation |
| --- | --- | --- |
| Bass | `src/core/bass_character_intelligence.h`, `src/core/track_scan_session.h`, PCM integration test, WAV bridge and shared evidence adapter | Existing classifier is exercised through its real host-side PCM scan path and can consume the exact ephemeral shared-scene WAV. |
| Rhythm | `specialists/rhythm_percussion/features.py`, tests and shared evidence adapter | Initial mono-envelope diagnostic extractor; not a perceptual classifier or beat tracker. |
| Tonal | `specialists/tonal_harmonic/evidence_adapter.py`, `tests/tonal_shared_wav_diagnostic.cpp`, test-side Bark tonality and harmonicity research | Research-only one-frame PSD diagnostic on the exact shared WAV; not a canonical production PSD path or perceptual masking estimator. |
| Spatial | `specialists/spatial_production/` generator, measurements, audits and training workflows | Active research specialist; labels remain synthetic construction truth and DSP proxies, not human perceptual Gold. |

## Shared evidence and scene integration

The shared v1.0.0 evidence contract supports track, interval, frame and event time scopes; namespaced features; explicit validity, units, support, provenance and confidence status. The evidence exchange coordinator validates records, rejects mismatched analysis IDs and duplicate specialist submissions, and preserves specialist ownership. It does not fuse features, recalibrate confidence or promote proxies to labels.

The scene manifest binds a common scene/analysis identity to an exact audio SHA-256, sample rate, channel count, duration, split and declared specialist versions. It rejects paths and construction targets in the identity record. The scene exchange coordinator validates the manifest and evidence against the same analysis ID.

## Shared-waveform integration

`specialists/shared/shared_scene_runner.py` renders one deterministic procedural stereo PCM16 WAV, hashes its exact bytes, sends a decoded mono downmix to Rhythm and the same WAV to Spatial, and exchanges their evidence against one scene manifest. A host-only C++ bridge can read that same ephemeral WAV, decode PCM16 in bounded blocks, feed the existing `AdaptiveTrackScanSession`, call the existing `BassCharacterIntelligence::classify`, and serialize the resulting measurements for the Bass evidence adapter.

The bridge validates RIFF/WAVE structure, PCM format, bit depth, channels, sample rate, block alignment, data length and chunk bounds. It is a test/host integration utility, not a production API or real-time callback. The WAV is held in a temporary directory and deleted after the run; no WAV or raw audio is committed. Synthetic renderer settings are not passed to extractors as features.

With the Bass bridge enabled, the common-scene exchange includes Bass, Rhythm and Spatial; Tonal is explicitly reported as missing. With both native bridges enabled, the four-specialist integration path sends the exact same ephemeral WAV to Bass, Rhythm, Tonal and Spatial. Tonal selects one center frame, applies a symmetric Hann window, computes a one-sided power-per-Hz periodogram normalized by window energy, and calls the existing test-side Bark extractor. The bridge emits frame index, start/end time, sample rate, FFT size, hop size, window identity, normalization and PSD reference. It does not add the test-side extractor to the production DSP library. Bass participation means the existing classifier was invoked on the same audio bytes, not that its output is perceptually validated or necessarily sufficient for every scene. Tonal output remains `dsp_proxy` provenance and is not perceptual truth. Neither bridge performs feature fusion, shared learning or real-time processing.

## Bass shared-WAV checkpoint — verified 2026-12-22

The CTest integration `shared_scene_bass_bridge_integration` invokes the Python shared-scene runner with the compiled bridge path. It verifies that Bass, Rhythm and Spatial participate in one scene exchange, Tonal is explicitly missing, the evidence packet contains three records, fusion remains disabled, construction truth is not used as features, and temporary audio is not retained.

**Exact verification:** bridge fix commit `c694c74`, CI run [`51060055208`](https://github.com/Cryptic-Systems/Psychic/actions/runs/51060055208). Linux and Windows build/unit tests, Android NDK, Flutter FFI and dataset-contract validation passed; macOS was skipped.

## Tonal adapter checkpoint

`specialists/tonal_harmonic/evidence_adapter.py` serializes one 24-band diagnostic frame into four namespaced feature families per Bark band: partial spectral flatness, peak prominence, peak-energy concentration and peak frequency. It uses frame scope, explicit extractor status mapping, null values for non-valid states, and `dsp_proxy` provenance. It requires caller-supplied timing, sample rate, FFT size, hop size, window identity, PSD normalization and PSD reference. Frame index and timing must agree with FFT/hop geometry. Unsupported bands may have zero spectral support and remain explicitly `not_observable`. Spectral-bin coverage is reported separately from confidence; no confidence is invented.

The adapter does not compute PSDs or assert that its input came from a production analysis path. The research bridge supplies a declared test-only PSD with complete metadata, but the current Tonality PSD view lacks window identity, hop size and normalization metadata, and no canonical production PSD producer has been found in `src/`. A test-only FFT/window pipeline must not be mislabeled as canonical production evidence.

## Four-specialist shared-WAV checkpoint — verified 2026-12-22

The initial CMake include-path failure was corrected by adding `${CMAKE_SOURCE_DIR}/src` to the research Tonal bridge target. No DSP algorithm or measurement semantics changed.

**Exact verification:** fix commit [`4949d7ac`](https://github.com/Cryptic-Systems/Psychic/commit/4949d7ac305bbc54cb52b52589b235e8c7b6c5f9), CI run [`51065466298`](https://github.com/Cryptic-Systems/Psychic/actions/runs/51065466298). Linux and Windows each passed all 70 CTest tests, including `shared_scene_bass_bridge_integration` and `shared_scene_four_specialist_integration`; Android NDK, Flutter FFI and dataset-contract validation passed; macOS was skipped. The four-specialist test confirms common-WAV evidence exchange with no fusion, no construction-truth feature leakage and no retained audio.

## Matched-scene counterfactual harness — initial implementation

`specialists/shared/counterfactual.py` adds a one-factor-at-a-time comparison over two independently rendered shared scenes. It requires identical seed and exactly one changed `SceneConfig` field, confirms equal sample rate/channel count/duration/split and distinct audio hashes, requires identical specialist participation and feature-name sets, and validates both evidence packets against the shared contract. For each specialist-owned feature it reports the before/after status, numeric delta only when both sides are valid, and provenance on both sides. It reports status transitions and valid-value changes without combining features or making perceptual correctness claims.

The shared-scene runner can accept an explicit `SceneConfig` and returns validated specialist evidence records for downstream diagnostics. The CTest injects both native bridge executables into the counterfactual runner and evaluates five one-factor pairs. The repository-wide dataset-contract job discovers Python tests without compiling native bridges, so the native matrix test is explicitly skipped there unless both bridge paths are supplied; the dedicated CTest remains strict because it supplies and checks both executable paths. This keeps broad Python discovery independent of native build artifacts. Five one-factor pairs are: stereo width, movement extent, source spacing, synthetic reverb decay and source-level balance. Every pair is run through Bass, Rhythm, Tonal and Spatial on the same exact WAV within each scene; the reference and variant have distinct hashes, while all non-target configuration fields remain fixed. The test checks participation, schema/status availability and no-fusion semantics, but deliberately does not assert that a particular feature must change or that a feature delta is perceptually correct. This is a controlled sensitivity harness, not yet a broad benchmark or proof of specialist utility.

## Repeated-seed counterfactual response diagnostics

The matrix now repeats all five controlled factors across three deterministic seeds (512, 913 and 2027), yielding 15 matched pairs and 30 scene renders through the four independent specialist paths when the native bridges are present. Each pair still changes exactly one renderer field, and each specialist sees the same ephemeral WAV within that pair.

The matrix summarizer groups observations by factor, specialist and feature without pooling unlike feature units. For each feature it reports valid-pair count, changed-value count, status transitions, median delta, median absolute deviation and nonzero direction consistency. Each factor report records the unique replicate seeds and rejects missing or duplicate seed identities, changing specialist participation, changing feature sets, inconsistent counts and non-finite deltas. These are descriptive repeatability summaries only; three synthetic seeds do not establish statistical significance, real-recording generalization or perceptual validity. They do not infer cross-specialist agreement or fuse evidence.

The native CTest now writes a machine-readable JSON artifact when its report path is supplied by CMake. The artifact contains experiment metadata, the feature-level summary and each matched comparison (including seed, statuses, deltas and provenance), but never audio bytes or temporary WAV paths. Linux CI uploads it as `four-specialist-counterfactual-diagnostics-linux` for inspection. This makes the synthetic responses auditable rather than leaving only pass/fail assertions; it does not change their research-only interpretation.

## First repeated-seed response review — verified 2026-12-22

The first uploaded matrix was downloaded and inspected from CI run [`51085142686`](https://github.com/Cryptic-Systems/Psychic/actions/runs/51085142686), commit [`483229e`](https://github.com/Cryptic-Systems/Psychic/commit/483229e27da6ae812d250c24199b18bec89a25a8). The artifact contains 15 matched pairs, 30 scene renders and three seeds per factor. All four specialists had 100% valid feature coverage in every factor/seed group; this is coverage on this generated test matrix, not evidence of real-world coverage.

Descriptive observations from the 5 × 4 factor/specialist groups:

- Spatial emitted at least one changed valid feature in 20/21 features for each of the five factors. The sole invariant feature was `pan_autocorrelation_peak_lag_windows`. Direction consistency was high for movement extent (1.00), stereo width (0.983), source-level offsets (0.967) and reverb decay (0.925); source spacing was lower (0.733). These aggregate figures describe repeatability of nonzero directions, not accuracy or useful sensitivity. Several changed features have extremely small deltas, so raw changed-feature counts must not be treated as effect size.
- Tonal was invariant across all 96 features for source-level offsets and source spacing. This is consistent with the current one-frame PSD/Bark diagnostic representation not encoding those scene controls; it is not proof that tonal perception is unaffected. For movement, reverb and stereo width, 72–73 of 96 features changed.
- Bass changed 3–5 of 5 features per factor; Rhythm changed 4–8 of 9. Their direction-consistency summaries are high on some factors, but small feature counts and synthetic-only evidence limit interpretation.
- All groups had zero status transitions and full valid-pair coverage. This means the current controlled scenes did not exercise abstention/invalidity behavior; robustness and selective coverage remain untested.

The most actionable next experiments are therefore (1) add controlled spatial/tonal scenes that separate source spacing, source-level balance and stereo geometry, then test whether the extractor's measured representation should respond; (2) inspect absolute deltas relative to each feature's meaningful scale instead of relying on changed/not-changed counts; and (3) add deliberate low-support, out-of-range and ambiguous scenes to exercise abstention/status transitions. Do not add artificial sensitivity merely to make every factor change every feature. Preserve specialist ownership and no-fusion semantics.

## Next implementation gates

1. Review the first repeated-seed results for features with weak support, unstable direction or frequent status transitions; do not promote any feature solely because it responds to a synthetic control.
2. Characterize support/abstention and failure cases; only consider cross-specialist correlation after repeated scenes provide enough paired observations and feature semantics are compatible.
3. Identify or define the canonical PSD producer and its window/normalization/hop metadata contract before any Tonal production runtime integration.
4. Define typed cross-specialist evidence relations only after the measurements and semantics they connect have passed independent tests.
5. Evaluate any cooperative challenger against independent specialist baselines on held-out scenes, with selective risk, abstention and rollback gates.

## Guardrails

- This inventory is a code/document and CI evidence audit, not a perceptual quality score.
- Synthetic tests validate software mechanics and renderer-setting recovery only; they do not establish human perceptual truth.
- Gold remains human-reviewed. Synthetic construction truth and DSP proxies retain distinct provenance.
- No raw audio or generated WAV artifacts are committed.
- No production or Resonate behavior is changed by this inventory.
