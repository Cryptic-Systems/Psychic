# Psychic model training — data contract and readiness

## Current position

**Architecture update (2026-12-30): acoustic-first bass classification is the
preferred research direction.** Psychic already contains the deterministic
host-side `BassCharacterIntelligence` classifier in
`src/core/bass_character_intelligence.h`. Do not create a competing
classifier or treat the 19-value learned-model feature vector as a complete
description of bass character. First audit and extend the existing classifier's
measurements, evidence rules, confidence and abstention behavior.

The operational order is:

1. Extract objective, loudness-normalized acoustic measurements from the audio.
2. Apply versioned, inspectable rules for the four bass-character profiles.
3. Return a class only when its evidence and confidence gates are met;
   otherwise return `indeterminate`.
4. Store rule outputs as **silver/provisional** labels with the exact rule
   version and measurement evidence. Never promote them to gold.
5. Train a learned model only as a separately evaluated approximation or
   complementary model. A model trained on labels from the same rules is
   learning to reproduce those rules; it is not independent confirmation.
6. Evaluate against a blinded, independently sourced gold set and report
   per-class precision/recall, calibration, coverage, abstention and
   disagreement—not just overall accuracy.

The current `BassCharacterIntelligence` thresholds are an existing baseline,
not scientifically calibrated final boundaries. Its current deep/upper
comparison uses 50/100 Hz and 200/400 Hz prominence bands. Those coarse
measurement bands do not establish a dedicated 20–60 Hz sub-bass measurement.
The names and boundaries must be validated against the actual filter responses
and expanded if the intended categories require finer low-frequency resolution.
The current report's confidence is a rule score, not a calibrated probability.


Psychic has a deterministic, versioned 19-value track-content feature vector
(schema version 1) in `src/core/track_content_features.h`. It is a feature
contract, not a trained model. The current supported supervised target in the
dataset validator is the existing bass-character taxonomy:

- `indeterminate`
- `deep_sub_dominant`
- `upper_bass_dominant`
- `transient_weighted`
- `broad_or_balanced`

This is the first narrow task to validate before attempting a broader genre,
production-style, or musical-section model. The current whole-track feature
vector does not contain enough temporal or semantic evidence to claim reliable
verse/chorus/drop recognition or fine-grained genre identification.

## Annotation quality

Use `docs/ACOUSTIC_FIRST_BASS_CLASSIFICATION.md` as the primary classifier specification. The human annotation guide is now a blinded independent-audit and gold-set protocol, not the primary source of operational labels. Human gold labels must be collected without showing the classifier output, then adjudicated separately. Rule-generated labels remain silver. For artist/album/recording-family separation, supply an opaque `split_group_id` in the acquisition manifest; all rows sharing that value are assigned to the same deterministic split. If omitted, the pipeline falls back to `track_group_id`, which prevents same-track leakage but cannot by itself prevent artist or album leakage. The dataset validator independently enforces the CC0-1.0 / CC-BY-4.0 training allowlist and checks split-group integrity.

## Dataset format

Training input is UTF-8 JSON Lines: one record per analysis example. Required
fields:

- `record_id`: unique opaque example identifier.
- `track_group_id`: opaque identifier shared by every example derived from the
  same source track. Never use artist/title, account identifiers, or personal
  data as IDs.
- `split`: `train`, `validation`, or `test`.
- `feature_schema_version`: exactly 1.
- `features`: exactly 19 finite normalized values in [0, 1], in the order
  defined by `TrackContentFeatureExtractor::feature_names`.
- `labels.bass_character`: one of the supported taxonomy values above.
- `provenance`: non-empty `source`, `license`, `attribution`, and
  `labeler`, plus `label_confidence` in [0, 1].

Do not commit copyrighted audio, raw listening histories, or private user
feedback to the repository. Store audio in an appropriately licensed,
access-controlled dataset location. Commit only approved metadata/features or
a small synthetic fixture. Dataset provenance must be auditable.

## Validation

Run:

```sh
python -m unittest tests.test_training_dataset_validator -v
python tools/model_training/validate_dataset.py /path/to/approved_dataset.jsonl
```

The validator checks JSONL structure, feature schema/version/ranges, target
taxonomy, label confidence, provenance fields, unique record IDs, and
track-group split integrity. It can optionally require all three splits.
It intentionally does not fabricate labels, infer licenses, or silently
repair malformed data.

All examples from one source track must remain in exactly one split. For a
future windowed dataset, group splitting must happen before any window
generation. Otherwise near-duplicate windows from the same recording can leak
between training and evaluation and inflate reported accuracy.

## Baseline trainer

A first deterministic multinomial logistic-regression baseline is available at
`tools/model_training/train_baseline.py`. It has no third-party ML dependency.
It validates the dataset before training, learns only from the train split,
selects the epoch using validation macro-F1, and evaluates the held-out test
split after model selection. The JSON artifact records the feature/model schema
versions, label order, weights, biases, dataset SHA-256, selected epoch, and
per-class test metrics/confusion matrix.

Example invocation after an approved dataset is prepared:

```sh
python tools/model_training/train_baseline.py approved_tracks.jsonl \
  --output build/models/bass_character_baseline.json
```

The default minimum is five training examples per class, and every class must
also be represented in validation and test. This is a pipeline smoke threshold,
not evidence of statistical sufficiency or release readiness. Synthetic fixtures
exercise the trainer in CI; they are never used as product training data.
The test split must not be used to tune features, thresholds, or hyperparameters.

## Training gates

The rule-based acoustic classifier may be developed and tested before a learned-model training run. A learned model trained from rule-generated labels is a rule-distillation experiment, not independent discovery. We will begin an independently evaluated supervised training run only when:

1. The dataset contains enough independently sourced and licensed tracks for
   each target class, with no class represented only by synthetic fixtures.
2. Operational silver labels carry a versioned rule ID, measured evidence and
   confidence; independent gold labels are blinded, independently reviewed,
   and never inferred from those same rules.
3. Train/validation/test splits are track-group disjoint and cover the
   intended genre, mastering, recording, and production diversity.
4. Baseline metrics are recorded per class (precision, recall, F1, confusion
   matrix), plus calibration and abstention behavior. Overall accuracy alone
   is insufficient.
5. A held-out test set remains untouched until model selection is complete.

The initial learned model should be a small interpretable baseline. Compare it
against both the deterministic classifier and the independent gold reference.
Agreement with the rules alone is not evidence of correctness. A model must
show useful performance on held-out independent gold and must abstain at low
confidence.

## Runtime and safety

Model inference must run off the real-time audio callback. The model may
recommend bounded content classifications or policy inputs; existing
deterministic DSP, route confidence, headroom allocation, peak protection,
and user controls remain authoritative. No model may bypass those safeguards.

Genre/production-style and musical-section awareness are separate future
targets. They require suitable labels and richer temporal features, not merely
relabeling the current 19-value summary vector. The dataset schema and model
version must be bumped when feature order, normalization, labels, or target
semantics change.


## Offline audio feature extraction

The native executable `psychic_extract_track_features` uses Psychic's own
`AdaptiveTrackScanSession` and `TrackContentFeatureExtractor`; it does not
reimplement the 19 features in Python. It accepts RIFF/WAVE PCM (16/24/32-bit)
and IEEE float32, mono through 8 channels, and supported sample rates from
8–384 kHz. It streams blocks and retains no whole-track PCM. The Python
preparation step uses FFmpeg to decode other audio formats to temporary
48 kHz stereo float32 WAV files, then invokes the native extractor.

Build:

```sh
cmake -B build -DCMAKE_BUILD_TYPE=Release -DDSP_BUILD_TESTS=OFF -DDSP_BUILD_EXAMPLES=OFF
cmake --build build --target psychic_extract_track_features --parallel
```

Prepare a dataset from the verified acquisition cache:

```sh
python tools/model_training/prepare_dataset.py \
  /path/to/dataset-cache/manifest.lock.jsonl \
  --dataset-root /path/to/dataset-cache \
  --extractor build/tools/model_training/psychic_extract_track_features \
  --output /path/to/psychic-bass-character-v1.jsonl
python tools/model_training/validate_dataset.py \
  /path/to/psychic-bass-character-v1.jsonl
```

Every training example must already have a human-reviewed
`bass_character` label, a labeler identity, and label confidence in the
acquisition lock. The preparation script never guesses labels from audio,
artist, filename, genre tags, or metadata. One record per source track is
required. The split is assigned deterministically from the opaque track-group
ID (70/15/15); artists and near-duplicate recordings should also be grouped
before splitting when metadata permits. A production dataset review should
check artist/album/source leakage before training.

The manual GitHub Actions workflow `Extract Psychic training features`
runs on a self-hosted runner with FFmpeg preinstalled and the audio cache
available on its persistent disk. It builds the same native extractor, emits
the JSONL, validates it, and uploads only the feature dataset artifact. It
does not upload raw audio. The workflow is deliberately not triggered on
ordinary pushes.


## Controlled first training run

The manual workflow `Train Psychic bass-character baseline` accepts an already
prepared JSONL dataset on the self-hosted runner. It reruns dataset validation,
requires all three splits, defaults to at least 25 labelled training examples
per class, trains the deterministic logistic-regression baseline, and uploads
the experimental JSON model plus held-out metrics as a short-lived Actions
artifact. It does not deploy or package the model into Psychic/Resonate.

The default 25 examples per class is only an initial smoke threshold. Before
calling a model useful, we need substantially broader track, artist, genre,
production and mastering diversity, an agreed label rubric, independent
review, and a held-out evaluation that is large enough to estimate errors.
The existing trainer's minimum of five is retained for synthetic unit tests
only; the manual workflow raises the default to 25 to discourage premature
runs.


## Dataset readiness gates

The validator reports annotation-confidence coverage and exact duplicate audio
digests in its JSON summary. Exact SHA-256 matches across distinct record IDs
are rejected: byte-identical audio must not silently count as independent
training examples. This is exact duplicate detection only; it does not detect
transcoded or acoustically similar recordings. Related masters, edits, and
artist/album families still need stable opaque `split_group_id` values and
human curation.

The training workflow requires every annotation to have confidence >= 0.75.
The validator can be run more permissively for exploratory review, using
`--min-label-confidence` and `--max-low-confidence-fraction`; its default
settings report quality without imposing a confidence gate. Confidence is an
annotator evidence rating, not a calibrated probability. Low-confidence
examples should be reviewed or adjudicated rather than silently discarded.


## Class-balanced baseline training

The experimental softmax baseline now applies normalized inverse-frequency
sample weights computed from the training split only. Each class therefore has
equal aggregate loss weight, while the average per-example weight remains one.
Validation macro-F1 still selects the epoch; validation balanced accuracy is
reported alongside it. The held-out test split is evaluated only after epoch
selection and reports accuracy, balanced accuracy, macro-F1, per-class
precision/recall/F1, and the confusion matrix.

The model artifact records training class counts, the exact class weights, and
the weighting strategy for reproducibility. This is a baseline imbalance
mitigation, not a substitute for collecting representative examples. A small
or narrow class remains a data-quality problem even when weighted training
runs successfully. No deployment threshold is inferred from the test set.


## Confidence calibration, abstention, and heuristic comparison

The experimental model artifact is schema version 2. After epoch selection by
validation macro-F1, temperature scaling is fitted by a bounded grid search
minimizing validation negative log-likelihood. It rescales softmax confidence;
it does not guarantee calibration under a different deployment distribution.

A validation-only policy selects a global minimum probability and tighter
per-predicted-class thresholds where validation support is sufficient to assess
the target precision. Otherwise a class falls back to the global floor.
Predictions below threshold are abstentions (no class output), not the
taxonomy class `indeterminate`. The artifact reports coverage, selective
accuracy, selective macro-F1, and per-class acceptance. The held-out test split
is never used to fit temperature or thresholds.

The native extractor exports the existing deterministic bass-character
heuristic alongside the features from the same track scan. Preparation carries
that optional prediction into JSONL, and training reports its held-out metrics
beside model metrics on the same test tracks. Heuristic `indeterminate` is a
real taxonomy outcome and is distinct from model abstention.

These are offline evaluation improvements; synthetic CI fixtures validate mechanics,
not real-world model quality. A bounded C++ inference API and Dart artifact loader
now accept schema-v2 coefficients and calibration metadata. The completed-scan
bridge extracts the exact schema-v1 features used by training and returns the
heuristic result alongside the model result. Dart selects the model only when
its calibrated policy accepts it; otherwise the heuristic remains authoritative.
This is opt-in host integration, not an automatically bundled or deployed model.


## Bounded runtime inference contract

The native library now exposes `dsp_bass_character_model_predict` for a
host-loaded schema-v2 model. The host parses the JSON artifact off the audio
thread and copies its ordered class IDs, weights, biases, temperature, and
global/per-class thresholds into the fixed-size C structure. The native
inference function validates both schema versions, dimensions, class IDs,
finite/range constraints, and thresholds before computing a stable softmax.

The API performs no heap allocation and does not mutate the DSP engine. It is
host/control-thread only, never an audio-callback operation. A valid prediction
can still have `accepted=0`; in that case the raw predicted class and
confidence are diagnostic only, and the host must retain Psychic's deterministic
heuristic result. The API does not silently convert abstention to the
`indeterminate` taxonomy class.

This is an inference contract, not a bundled or deployed model. Hosts remain
responsible for loading and verifying the artifact, and the model must not
bypass device confidence, shared headroom, peak protection, or manual controls.


## Completed-scan inference bridge

`dsp_track_scan_extract_content_features` accepts only a completed native scan.
It returns the canonical 19-value normalized vector plus Psychic's existing
heuristic bass-character class and confidence. This prevents a host from
reimplementing the training feature transform or comparing predictions from
different analysis passes.

Flutter's `DspTrackScanSession.assessBassCharacterModel` combines extraction,
native inference, and fallback selection on the host/control thread. It reports
both model and heuristic outcomes for diagnostics. The effective class is the
model class only when the model is valid and accepted; an abstention or invalid
model leaves the heuristic result unchanged. This does not yet alter the
autonomous bass policy or live EQ/bass controls: a model result is advisory
until separately evaluated and explicitly integrated under the existing safety
and headroom policies.


## Guarded model evidence in autonomous bass policy

A completed scan can be assessed with the optional schema-v2 model, then the
result can be attached to the autonomous request using
`withBassCharacterAssessment`. Only a valid, accepted model prediction is
forwarded. The native policy independently enforces a 0.60 confidence floor;
otherwise it falls back to Psychic's deterministic bass-character heuristic.

Model evidence affects only the character-dependent restraint factor in the
bass request calculation. It does not directly set gain, alter adaptive EQ,
authorize virtual bass, change output-device limits, or allocate headroom.
The shared headroom allocator, peak reserve, safety margin and route confidence
remain authoritative. Invalid accepted model evidence rejects the combined
request. An abstention, invalid prediction or sub-floor confidence retains the
heuristic result. Hosts must obtain the assessment and build the decision from
the same completed scan and route generation; discard it on track replacement
or route change.


## Metadata-assisted weak supervision and semantic learning

`tools/model_training/metadata_weak_supervision.py` exports a separate
experimental metadata-labelled corpus. It joins source metadata to Psychic's
existing 19-value feature checkpoint by track ID and preserves the existing
human annotation checkpoint unchanged.

The exporter deliberately separates three targets:

- **Bass character:** a silver label is emitted only when the description or
  tags contain one unambiguous, explicit bass-character phrase. Genre names
  alone (for example Electronic or Rock), mood words, artist identity, and
  track titles are never treated as evidence of bass character. Silver
  confidence is capped at 0.70.
- **Genre:** a multi-label target derived from the dataset's genre categories.
- **Mood and instrumentation:** separate multi-label targets derived from
  descriptive tags and description text. These are not merged into the
  bass-character target.

Existing human bass annotations always take precedence and remain marked
`gold`; metadata-derived bass labels are marked `silver`. Rows without
sufficient bass evidence retain semantic targets but have no bass label.
Ambiguous matches are not guessed. Each output row includes evidence,
confidence, source, track identity and attribution.

Only explicit CC0-1.0 and CC-BY-4.0 licence URLs are accepted. NC, ND, SA,
missing, or unrecognized licence declarations are excluded from the export.
The source attribution and original page are retained. This conservative
allowlist is intentional; do not broaden it without a separate legal review.

Example (after downloading the metadata rows as JSONL and the two existing
private checkpoint JSON files):

```sh
python tools/model_training/metadata_weak_supervision.py metadata.jsonl \\
  --features fma_features_v1.json \\
  --annotations fma_annotations_v1.json \\
  --output build/data/fma_metadata_silver.jsonl \\
  --report build/data/fma_metadata_silver_report.json
python -m unittest tests.test_metadata_weak_supervision -v
```

The output is an auditable **silver-label export**, not an input accepted by
the current gold-only `train_baseline.py`. Before any silver data participates
in optimization, the trainer must support confidence-weighted loss, separate
gold/silver metrics, and gold-only validation/test splits. Silver examples
must never be used to claim held-out accuracy. The metadata semantic targets
also require their own multi-label training heads and task-specific metrics;
they must not be folded into the bass-character classifier.

For the current small pilot, artist-level split groups are used to reduce
artist leakage. This may leave some splits empty or class coverage sparse;
the readiness report must be inspected rather than weakening split integrity.
The exporter does not train, deploy, or change Psychic runtime behavior.


## FMA metadata pilot — 2026-12-13

The first metadata-assisted pilot export is stored in the private dataset
repository at `pilot/exports/fma_silver_export_v1.jsonl`, with its report at
`pilot/exports/fma_silver_report_v1.json`. The source metadata snapshot is
`pilot/metadata/fma_metadata_v1.jsonl`. All 33 feature-checkpoint tracks
matched source metadata and passed the CC0-1.0 / CC-BY-4.0 allowlist.

The pilot contains 15 existing human bass annotations (gold) and one
unambiguous metadata-derived bass label (silver). The remaining records retain
their separate semantic targets without a bass-character label. The pilot's
artist-group split is 18 train, 4 validation and 11 test records. Gold bass
labels by split are sparse: train has 7 examples across only three classes,
validation has 4 examples, and test has 4 examples. The training split does
not contain every class, and the total count is far below the controlled
workflow's 25-per-class target. **Do not train or deploy a bass model from this
pilot.** Keep collecting licensed feature records and human gold labels.

The metadata semantic targets are useful for building and validating the
separate genre, mood and instrumentation data path, but they are metadata
supervision—not audio-ground-truth labels. Any later semantic model must be
evaluated against independent human-reviewed labels before making claims about
what Psychic hears in audio.

The Hugging Face Jobs execution attempt was blocked by the account's
compute/billing requirement (HTTP 402). The export was therefore produced
through the connected dataset workflow and uploaded successfully; no paid
training job was started and no model weights were generated.


## Confidence-weighted experimental multi-task trainer

`tools/model_training/train_multitask_weak.py` is a separate experimental
trainer for the metadata-assisted corpus. It does not change or replace the
gold-only `train_baseline.py` workflow.

For bass character, only train-split rows with a `gold` or `silver` tier are
eligible. Per-example loss is weighted by the recorded confidence; silver
examples receive an additional configurable down-weight (default 0.5).
Validation and test metrics are calculated from gold-tier rows only. The
default minimum is 25 training examples per class; below that threshold the
bass head is explicitly marked blocked and no bass coefficients are emitted.

Genre, mood and instrumentation are three independent one-vs-rest logistic
head collections. They train only on their own train-split metadata targets.
Because metadata omissions are not reliable negatives, the semantic heads use
a positive-unlabeled objective: explicit metadata positives receive their
confidence weight, while unlabeled examples receive only a small configurable
negative penalty (default 0.05). The artifact records this assumption and its
weight. The current FMA metadata does not contain human-reviewed semantic
holdouts, so the artifact explicitly reports no semantic validation/test metrics.
These heads are experimental metadata predictors, not claims about what the
audio itself contains or how a listener would perceive it.

Example:

```sh
python tools/model_training/train_multitask_weak.py fma_silver_export_v1.jsonl \
  --output build/models/psychic_multitask_weak_v1.json
python -m unittest tests.test_train_multitask_weak -v
```

The artifact is marked `not_deployable_experimental_artifact`. It is not
compatible with the native bass-character inference schema and must not be
loaded by Psychic or Resonate. A later promotion requires a larger balanced
gold dataset, independent human-reviewed semantic labels, calibration and
held-out evaluation. The exploratory trainer deliberately does not wait for a large per-class
minimum: it can fit an early experimental model from confident silver plus
gold labels as soon as two classes are represented. The separate gold-only
baseline and deployment gates remain unchanged.


## Psychic learning-progress export

`tools/model_training/export_learning_progress.py` packages autonomous
observations into a portable JSON bundle and an optional Markdown summary.
The input is JSONL with one record per observation and these required fields:
`record_id`, `track_id`, `observed_at`, `model_version`,
`dataset_version`, and a `predictions` object. Each task prediction has a
label and confidence in [0, 1]. Prediction provenance is retained; autonomous
DSP output defaults to `autonomous_dsp`, while metadata-derived silver must
identify itself as `metadata_weak_supervision`.

All predictions are exported as **silver**. A gold label is accepted only when
the record explicitly includes `human_reviewed: true` and a non-empty
`reviewer_id`. This prevents model output from silently becoming ground
truth. Optional `training` and `evaluation` objects are preserved verbatim.
Any supplied evaluation object must explicitly set `gold_only: true`; this
prevents silver-only scores from being represented as gold evaluation. The
bundle includes model/dataset versions, a SHA-256 digest of the input,
silver/gold counts, and label or confidence changes relative to an optional
previous export. Comparisons are keyed by track and task and identify the model
versions and confidence values on both sides.

Example:

```sh
python tools/model_training/export_learning_progress.py psychic_observations.jsonl \
  --output build/exports/psychic_learning_progress.json \
  --report build/exports/psychic_learning_progress.md \
  --previous build/exports/previous_observations.jsonl
python -m unittest tests.test_export_learning_progress -v
```

The Flutter DSP binding now provides
`LearningProgressObservation.fromBassAssessment` as a host-side adapter for
completed bass-character scan assessments. It emits the exporter's canonical
JSONL fields, records the effective accepted-model prediction or deterministic
heuristic fallback as `autonomous_dsp` / `silver`, and emits no bass label
when the analysis abstains. The host supplies an opaque track ID, unique
observation ID, timestamp, and model/dataset versions, then persists
`toJsonLine()` on its background/control thread. The adapter does not write
files or perform network I/O, and it does not run on the audio callback.

This is the runtime-to-export mapping contract, not an automatically enabled
collector in an application host. Host integration must call it only after a
completed scan and append the returned JSONL line to an explicitly opted-in
local export. Do not send raw audio, listening history, filenames, file paths,
or personal identifiers. Silver predictions may be candidates for
confidence-weighted training but never evaluation ground truth. Keep
validation/test evaluation gold-only.

## Stage 16 — blinded gold-label acquisition

`tools/model_training/build_gold_review_queue.py` creates a human-review queue
from the existing licensed silver export. It excludes records that already
have gold bass labels, preserves the pre-existing train/validation/test split,
and emits the original source page as a listening link. The default queue is
blinded: metadata-derived silver labels and confidence are hidden to reduce
reviewer anchoring. `--include-silver-hints` is an explicit triage-only
override and must not be used as a gold label.

Every queue row starts with `gold_label: null`, `reviewer_id: null`, and
`reviewed_at: null`. A reviewer must listen and choose a label independently;
the queue builder never promotes silver to gold or modifies the source export
or existing annotation checkpoint. Review results must be merged through a
separate audited annotation step with reviewer identity and timestamp.

Example:

```sh
python tools/model_training/build_gold_review_queue.py fma_silver_export_v1.jsonl \
  --output build/review/gold_review_queue.jsonl \
  --report build/review/gold_review_queue_report.json
python -m unittest tests.test_build_gold_review_queue -v
```

The queue preserves split membership so newly reviewed examples remain in
their original artist-group partition. Use train-split gold labels for fitting;
validation gold labels for calibration/model selection; and test gold labels
only for final held-out evaluation. Never move tracks between splits to make
the counts look balanced. Track per-class gold support separately for each
split and keep silver labels out of evaluation.

The first goal is to increase independent gold support across all four bass
classes, not to maximize the number of silver records. Aim for at least 25
gold examples per class in the training split before considering a controlled
training candidate, plus meaningful gold validation and test support for every
class. This is a data-readiness target, not a claim that 25 examples guarantee
quality. The existing experimental model remains a baseline and is not
deployable.


## Stage 17 — audited gold-review ingestion

\`tools/model_training/merge_gold_reviews.py\` merges completed review-queue
rows into a copy of the licensed source export. It is deliberately separate
from the queue builder and from model training.

A non-null gold label is accepted only when it is one of the four supported
bass-character labels and includes a non-empty reviewer ID plus a timezone-
aware ISO-8601 review timestamp. A reviewed abstention is retained as an
abstention; a pending row remains unchanged. The importer verifies the
deterministic review ID, source record identity, license, and original split.
It rejects duplicate reviews, unknown records, unsupported labels, modified
license/split metadata, and attempts to overwrite existing gold.

Accepted labels receive \`tier: gold\`, \`source: human_review\`, and confidence
1.0 with reviewer attribution. Silver labels are not promoted. Existing gold
rows and all split assignments are preserved. The report summarizes accepted,
abstained, and pending reviews and new gold counts by class and split.

Example:

\`\`\`sh
python tools/model_training/merge_gold_reviews.py fma_silver_export_v1.jsonl \\
  gold_review_queue_completed.jsonl \\
  --output build/data/fma_gold_reviewed_v1.jsonl \\
  --report build/data/fma_gold_reviewed_report_v1.json
python -m unittest tests.test_merge_gold_reviews -v
\`\`\`

This tool does not listen to tracks, infer labels, or train a model. Human
review remains the only route from silver/unlabelled data to gold.


## Online blinded gold-review portal — Stage 18

A lightweight browser-only review page is available at
`tools/model_training/review_portal/index.html`. It can be hosted as a static
page or opened locally. The reviewer selects the private JSONL queue file,
listens through each original source page, chooses one of the five rubric
labels, records confidence and an optional short rationale, then downloads a
completed JSONL file. The page performs no network upload and does not store
review data in browser storage. The reviewer ID should be an opaque alias, not
a real name.

The review page is intentionally blinded: it does not display silver model
hints. The output retains the original review ID, source record ID, license,
and split. Do not edit those fields. Import with:

```sh
python tools/model_training/merge_gold_reviews.py \
  fma_silver_export_v1.jsonl \
  psychic_gold_reviews_completed.jsonl \
  --output fma_gold_merged_v2.jsonl \
  --report fma_gold_merge_report_v2.json
```

Accepted human labels preserve the annotator's confidence (0–1) and optional
rationale. `indeterminate` is a valid gold outcome. Pending entries do not
change source annotations; abstentions remain non-gold. Existing gold labels
are immutable, and source license, record identity, review ID and split are
verified. Keep source audio and review files in the private dataset repository;
do not commit them or reviewer identity details to this public code repository.

For a high-quality production corpus, obtain independent second reviews and
adjudicate disagreements before release training. This first portal supports
a single blinded review pass; it does not claim inter-annotator agreement or
replace the independent-review gate.


## Bass weak-supervision pilot — stage B

The first controlled weak-supervision experiment is isolated to
`bass_character`. It adds
`tools/model_training/bass_weak_supervision.py`, which emits an auditable
probabilistic label distribution without changing the existing DSP classifier,
runtime inference, or Resonate integration.

The pilot currently combines three evidence families:

1. `spectral_shape`: a conservative rule over the 50/100 Hz versus
   200/400 Hz prominence features, gated by spectral confidence.
2. `transient_dynamics`: a transient-weighted vote requiring both high
   crest percentile and recurring high-crest duration, plus sufficient bass
   prominence and spectral confidence.
3. `explicit_metadata`: only an unambiguous bass-character phrase already
   extracted from licensed metadata. Genre names are never used as bass labels.

The existing native DSP heuristic is measured as a separate baseline, not
counted as another independent vote: it consumes overlapping signal features,
so treating it as independent would inflate confidence. Metadata evidence is
preserved in `weak_sources.bass_character_metadata` even when a human gold
annotation occupies `targets.bass_character`; this prevents gold review from
erasing the weak-source audit trail.

The label model estimates each source family's class-conditional vote
likelihoods with Laplace smoothing and class priors from **train-split
human-gold rows only**. Validation/test gold labels are not read during fitting;
they are used only for held-out reporting after predictions are generated.
Source families with fewer than the configured minimum train-gold coverage
(default five) are disabled. The output contains posterior probabilities,
source votes, abstention state, model version, and explicit training eligibility.
A silver label is never promoted to gold.

Run:

```sh
python tools/model_training/bass_weak_supervision.py approved_bass_corpus.jsonl \
  --output build/data/bass_weak_supervision_v0_1.jsonl \
  --report build/reports/bass_weak_supervision_v0_1.json
python -m unittest tests.test_bass_weak_supervision -v
```

This is a label-model pilot, not yet a trained replacement classifier. Its
posterior distributions are not automatically consumed by the production
trainer or packaged for runtime. Before soft-target training is enabled, we
must inspect source coverage/confusion, held-out gold metrics, calibration,
selective coverage, and disagreement examples. If the corpus lacks sufficient
train-gold coverage for a source, the model abstains from using that source
rather than inventing reliability. Synthetic unit fixtures test mechanics only
and are not evidence of perceptual accuracy.

Known limitation: the current feature schema has whole-track summaries, not
time-resolved bass envelopes or source separation. The weak labeler therefore
does not claim to identify 808s, kick drums, bass instruments, or musical
roles. This experiment remains research-only and cannot affect live DSP.
