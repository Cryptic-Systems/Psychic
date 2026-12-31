# Acoustic-first bass-character classification

**Status:** research architecture and implementation plan  
**Updated:** 2026-12-30  
**Scope:** four whole-track bass-character classes plus an indeterminate outcome

## Decision

Psychic will classify bass character from measured audio properties first.
The deterministic classifier already present in
`src/core/bass_character_intelligence.h` is the starting implementation.
We will extend and validate it rather than create a parallel classifier.

This system describes the acoustic behaviour of the signal. It does not infer
instrument identity, genre, artist intent, sound quality or listener taste.

## Outcomes

- `deep_sub_dominant`: sustained/recurrent low-frequency energy concentrated
  in the deepest measured bass region relative to the upper-bass region.
- `upper_bass_dominant`: stronger relative energy in the upper-bass body than
  in the deepest measured bass region.
- `transient_weighted`: bass impact dominated by recurring short attacks,
  supported by transient/crest statistics and temporal envelope evidence.
- `broad_or_balanced`: substantial bass energy distributed across the defined
  low-frequency regions without a decisive deep, upper or transient dominance.
- `indeterminate`: insufficient signal quality, insufficient frequency
  resolution, mixed evidence, unsupported content or low confidence.

The four categories are mutually exclusive *dominant-character outputs* for
the current taxonomy. Internally, Psychic should retain continuous measurements
and class scores so mixed signals are not destroyed by a forced one-hot label.

## Measurement contract

All measurements must be derived from the decoded audio, not filenames,
metadata, genre tags, artist identity or human descriptions.

### Required measurements

1. **Band energy:** energy-domain averages for explicitly documented low
   frequency bands, expressed relative to programme energy.
2. **Relative band ratios:** deep-to-upper and adjacent-band ratios in dB.
3. **Temporal envelope:** low-band RMS/envelope over time, including
   persistence, modulation and recurring bursts.
4. **Transient behaviour:** crest percentiles, transient density, attack and
   decay characteristics, and the fraction of active time exhibiting
   high-crest events.
5. **Signal quality:** active duration, silence, clipping/true-peak confidence,
   spectral confidence and analysis coverage.
6. **Robustness controls:** loudness normalization, channel aggregation rules,
   sample-rate handling and stable behaviour across mastering levels.

Use relative dB and energy ratios for classification. Do not rely on a fixed
absolute dBFS threshold as the category identity: overall gain and mastering
would otherwise change the answer. Absolute signal level remains useful for
quality checks, not as the sole bass-character criterion.

### Frequency-boundary audit

The current `BassCharacterIntelligence` implementation averages the existing
50/100 Hz and 200/400 Hz prominence measurements. The analyzer describes its
eight bands as log-spaced from 50 Hz to 6.4 kHz. These measurements are coarse
band summaries; they do not directly establish a dedicated 20–60 Hz band.
Before changing class thresholds, inspect the actual filter responses and
document passbands, centre frequencies, overlap and leakage. Add a dedicated
20–60 Hz measurement only if the extractor can support it accurately and
consistently across supported sample rates.

Do not rename a coarse 50–100 Hz proxy as a physically exact sub-bass
measurement. Preserve schema versioning when feature semantics or order
change.

### Existing filter implementation audit (2026-12-30)

The current host scan implements eight independent second-order band-pass
biquads with nominal centre frequencies **50, 100, 200, 400, 800, 1600, 3200
and 6400 Hz**, and a nominal Butterworth-like Q of **0.7071**. These are
overlapping centre-frequency measurements, not eight non-overlapping
frequency bins with hard lower/upper edges. At sample rates where a nominal
centre exceeds 45% of Nyquist, the implementation caps that centre at 45% of
the sample rate; therefore the 6.4 kHz channel is not a true 6.4 kHz centre at
low sample rates.

The existing 120 Hz one-pole low-pass is a separate broad bass-RMS diagnostic;
it is not a 20–60 Hz sub-bass detector. The current classifier averages the
50/100 Hz and 200/400 Hz centre-channel prominence values. Consequently,
"deep-sub dominant" is currently only a coarse relative low-frequency
prominence heuristic.

A new host-side regression test, `track_scan_spectral_response_tests`,
checks that each nominal centre produces the strongest corresponding channel
at 44.1 and 96 kHz, and that relative band prominence remains stable under a
12 dB input gain change. These tests verify implementation behaviour; they do
not establish final psychoacoustic class boundaries or prove the filters have
ideal passband isolation. Dedicated 20–60 Hz and adjacent bass-band filters
remain a planned feature-extension step.

## Rule engine

The rule engine must be deterministic, versioned and inspectable.

For each track it returns:
- class scores or comparable evidence margins for all four classes;
- selected class or `indeterminate`;
- confidence score, explicitly not called a probability until calibrated;
- measured values and evidence flags supporting the decision;
- rule-set version, feature schema version and abstention reason.

The existing implementation has initial rules:
- deep dominance: deep-band prominence and deep-vs-upper separation;
- upper dominance: upper-band prominence and inverse separation;
- transient dominance: high crest percentile plus recurring high-crest time;
- broad/balanced: broad low-frequency energy and small deep/upper separation.

These thresholds are provisional. Do not tune them against the held-out test
set. Add explicit competing-class margins and abstention for overlapping
profiles. A single isolated peak must never trigger transient-weighted.

## Labels and learning

### Silver / provisional

The rule engine may produce silver labels for eligible recordings. Each silver
record must retain the full measurement evidence, rule version, confidence,
audio hash, source/license provenance and artist/album split group.

A model trained on these labels is learning to approximate the rule engine.
It can be useful for compact inference or speed, but agreement with its teacher
is not independent evidence that either is correct.

### Gold / independent evaluation

Maintain a separate blinded gold set, annotated without access to machine
predictions, rule scores or feature plots. Use independent reviewers and
adjudication. Keep this set separate from rule-generated labels and prevent
artist/album/recording-family leakage across train, validation and test.

Only independent gold data can support claims about real-world accuracy.
Synthetic recipe labels are never real-audio gold or silver labels.

## Evaluation

Report:
- per-class precision, recall and F1;
- confusion matrix and balanced accuracy;
- coverage and indeterminate/abstention rate;
- confidence calibration and selective accuracy;
- class-specific false-positive patterns;
- performance by source, genre, mastering level, sample rate and recording
  family where lawful metadata is available;
- robustness under gain changes and channel-layout changes.

Compare the rule engine to the independent gold set. Preserve disagreement
cases for audit. Do not assume human majority is infallible; report agreement
and disagreement rather than automatically replacing acoustic results.

## Implementation sequence

1. **Stabilize current baseline:** fix CI invocation, run the native synthetic
   probe, retain its confusion matrix as a diagnostic only.
2. **Audit measurement physics:** document the actual filter passbands,
   band-energy calculation, channel aggregation and gain invariance.
3. **Extend features:** add dedicated low-frequency bands and temporal
   low-band envelope/attack/decay measurements where the audit shows gaps.
   Version the feature schema.
4. **Refine rules:** implement versioned class evidence, margins, calibrated
   confidence and explicit abstention; add adversarial and boundary tests.
5. **Build independent gold:** curate a blinded, licensed, diverse evaluation
   set with artist/album/recording-family split isolation.
6. **Evaluate and calibrate:** tune only on train/validation; open test once
   after the rule set is frozen.
7. **Train a learned model:** only if it offers a measurable benefit beyond
   deterministic rules on independent gold. Keep model inference off the
   real-time audio callback.
8. **Integrate conservatively:** return diagnostics to the host/control thread;
   do not let classification bypass headroom, peak protection, device
   confidence or user controls.

## Explicit non-goals

- No modification of the existing bass/virtual-bass audio generator.
- No inference of 808, kick, bass guitar or other instrument identity from
  these four character classes.
- No use of synthetic recipe labels as real-corpus labels.
- No automatic promotion of rule labels to gold.
- No claim that machine output is inherently unbiased or superior to humans.
  The objective is reproducibility, measurable evidence and auditable error.


## Bounded bass measurements (measurement-only stage)

The host-side PCM scan now calculates four additional bounded measurements using cascaded second-order Butterworth high-pass and low-pass sections:

- 20–60 Hz: deep-sub region
- 60–120 Hz: upper-sub / low-bass region
- 120–250 Hz: bass-body region
- 250–500 Hz: upper-bass body and harmonics region

These are explicit passband measurements rather than centre-frequency peaking filters. The values are accumulated as time-weighted band energy and exposed in the host analysis summary as absolute dBFS and integrated-RMS-relative prominence. They are diagnostic measurements only: classifier thresholds, the existing 19-value model feature schema, training labels, and playback processing remain unchanged. The adjacent filters have overlapping transition regions around their nominal cutoffs; they should not be interpreted as ideal brick-wall partitions.

A new regression test probes representative tones (40, 80, 180, and 350 Hz) at 44.1 and 96 kHz, checks that each tone selects its intended bounded band, and checks gain-normalized prominence invariance. Passing these tests establishes basic filter response and numerical stability, not classification accuracy on music.


## Versioned model-feature extension

The existing 19-value schema-v1 feature contract remains unchanged. An additive native TrackContentFeatureExtractorV2 now exposes schema v2 with 23 values: the original 19 values in the exact same order, followed by normalized prominence for the four bounded bass bands (20–60, 60–120, 120–250, and 250–500 Hz). Schema-v2 extraction rejects non-finite or out-of-range bounded measurements and preserves the original schema-v1 feature values exactly.

The native WAV extractor and supervised/unlabelled JSONL preparation accept an explicit schema selection (`--schema-version 1|2` for the extractor, `--feature-schema-version 1|2` for supervised preparation, and `--feature-schema-version 1|2` for unlabelled preparation); v1 remains the default. Prepared records carry their schema version, and the dataset validator accepts either 19-value v1 or 23-value v2 while rejecting mixed-version datasets. The supervised baseline trainer, gold-free weak-supervision trainer, and shared-unlabelled adapter now preserve and support the selected 19- or 23-value dimensions. Training still requires homogeneous schema data and the existing per-class support/eligibility gates; unlabelled records remain unlabelled and are not silently converted into targets. Existing v1 artifacts remain valid and are not silently reinterpreted. The v2 feature extension is integrated into the native inference C ABI and Dart host path, but it remains an experimental schema: no accuracy, calibration or deployment claim follows from successful builds or synthetic tests.

## Schema-v2 runtime migration contract

The current inference ABI is deliberately fixed to a 19-value feature vector and its public structs are consumed by existing hosts. Do not change the existing array dimensions or reinterpret schema-v1 fields in place: doing so would silently change C struct layout and risk breaking Resonate and other FFI consumers.

The runtime migration must therefore be additive:

1. Keep the existing schema-v1 extraction and prediction symbols, structs, Dart payload parsing, and model artifacts operational.
2. Add distinct schema-v2 model/vector ABI types with 23-value weight rows and distinct extraction/prediction entry points. Do not enlarge the existing DspBassCharacterModel or change the existing prediction symbol.
3. Carry the four bounded bass measurements through the public scan snapshot and Dart FFI layout in a versioned/additive way. Implemented as `DspTrackScanSnapshotV2` and its Dart FFI mirror; keep the original snapshot unchanged.
4. The Dart artifact parser dispatches on the explicit feature schema version and requires the exact matching feature count and weight-row length (19 for v1, 23 for v2). Continue rejecting unknown versions, mismatched dimensions, non-finite values and mixed/ambiguous metadata before allocating native payloads.
5. Keep v1 and v2 inference separate in tests, including ABI layout checks, feature ordering, v1 regression fixtures, v2 end-to-end scan extraction, invalid-value rejection, and abstention parity. Native end-to-end extraction and Dart artifact-dimension tests are now present; cross-platform CI remains pending.
6. Only after C ABI, Dart bindings, model parser, extractor and tests agree may the trainer accept schema-v2 datasets. A v2 artifact must never be produced for a runtime that cannot load and execute it.

The parallel native schema-v2 model representation, native runtime tests, public `DspBassCharacterModelV2` payload, and `dsp_bass_character_model_predict_v2` C ABI entry point are implemented additively. The versioned `DspTrackScanSnapshotV2` carries the four bounded bass-band RMS and prominence measurements without changing the v1 snapshot. `dsp_track_scan_extract_content_features_v2` builds the 23-value vector from a completed native scan. C API tests verify v2 snapshot measurements, finite/ranged features, exact preservation of the first 19 v1 values, and heuristic parity. Dart FFI now declares the v2 model, snapshot, extraction, and prediction symbols. The Dart artifact parser dispatches on explicit feature schema 1/2 and requires exact 19/23 feature counts and row lengths; high-level scan assessment and inference dispatch to the matching native ABI. Flutter tests cover v2 parsing and malformed dimensions. These changes are committed but have not yet passed fresh cross-platform CI. The supervised trainer and gold-free weak-label engine now accept homogeneous schema-v1 (19-value) or schema-v2 (23-value) datasets. The weak-label engine retains the original first-19 feature indices and rejects mixed-schema corpora. Runtime compatibility is covered by the schema-v2 native and Flutter CI checks; this is an engineering compatibility result, not evidence of classification accuracy.


## Gold-free weak-supervision pilot

The FMA silver-first workflow can run without completed human Bass reviews. A
review CSV, when present, is imported as gold; when absent, the base corpus is
used unchanged and the weak-supervision stage still runs.

The Bass label model uses two deliberately separate evidence families:
(1) the signal-measurement family, including the native heuristic as a
correlated baseline within that family, and (2) explicit bass-character
language in licensed metadata. Correlated DSP rules are not counted as
separate votes. A silver training label requires corroboration from both
families and a posterior score of at least 0.65; single-family votes and
disagreements abstain. Source weights are declared priors, not learned
reliability estimates, and the posterior is not a calibrated probability.

The model fits source coverage from train-split rows only. Validation and test
gold are evaluation-only; zero human-gold rows are required for the gold-free
fit. Silver labels remain silver and are never promoted to gold. The current
FMA workflow still extracts its legacy 19-feature schema-v1 checkpoint; the
weak-label engine additionally accepts schema-v2 23-feature rows while
preserving the original 19 feature positions. A successful run may therefore
produce no eligible Bass training examples if metadata evidence is sparse or
class support is inadequate. In that case the Bass head remains blocked rather
than relaxing corroboration or support gates.

## Gold-free acoustic structure discovery (2026-12-30)

The FMA Music Flamingo acquisition audit scanned 594 catalogue rows. It found
33 tracks already represented in the feature checkpoint, 561 rows whose
licence was missing or outside the current allowlist, and zero additional
eligible candidates. The acquisition limit was not the bottleneck. Do not
weaken licence checks or infer permission from a dataset's hosting location.

A separate unsupervised diagnostic, `acoustic_feature_clustering.py`, now
groups the existing Psychic feature vectors without creating Bass labels.
The scaler and K-means centroids are fitted on train rows only; validation and
test rows are assigned to the frozen train centroids. Artist/recording split
groups must remain isolated. Cluster IDs are arbitrary feature-space
partitions, not the four Bass classes, pseudo-labels, or evidence of
classification accuracy. Existing `targets` and `weak_sources` are
preserved unchanged. The workflow retains the assignments and an audit report
privately for inspection.

This gives the research pipeline a gold-free way to inspect recurring
acoustic feature structure while the licensed acquisition search is expanded.
It does not unblock Bass supervised/weakly supervised training: independent
evidence-family and per-class support gates remain in force. The next data
expansion must use a source with explicit per-record licence/attribution
provenance and enough new, diverse audio; no source is assumed eligible merely
because it is publicly downloadable.
