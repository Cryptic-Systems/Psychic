# Spatial specialist: first blind listening-pilot proposal

**Status:** proposal and annotation design only. No excerpts have been acquired, no reviewers recruited, and no labels collected. This document does not authorize dataset access, bulk acquisition, feature extraction, model training, raw-audio upload, or Resonate integration.

## 1. Purpose and research questions

The pilot tests whether independent listeners can make repeatable, bounded judgments about six audible dimensions in short stereo music excerpts:

1. Width
2. Depth
3. Placement
4. Movement
5. Ambience
6. Source separation

The pilot is not intended to infer recording or mixing techniques, exact pan values, venue, microphone setup, plug-ins, or artist/genre identity. It tests whether the dimensions are perceptually distinguishable enough to support later measurement research.

Primary questions:

- Which dimensions have usable inter-reviewer agreement?
- Which dimensions are frequently unclear or not observable from the excerpt?
- Do listeners naturally conflate width, ambience, depth, movement, or source separation?
- Are observations better represented as independent dimensions with uncertainty, rather than a single spatial taxonomy?

## 2. Sampling rationale

Use a small, deliberately diverse, legally cleared sample. The goal is coverage of perceptual situations, not statistical representation of all music.

### Proposed initial scope

- 30 excerpts for the first feasibility pass, matching the approved sampling matrix.
- 20-30 seconds each, with enough context to hear stable spatial cues.
- Stereo originals only for the primary pilot; mono or deliberately downmixed material may be used as explicit negative/control examples, never silently mixed into the main set.
- Broadly vary acoustic density, transient density, sustained content, number of audible layers, vocal/instrumental balance, and degree of spatial contrast.
- Include examples expected to be clear, ambiguous, and apparently absent for each dimension. Do not select only spectacular stereo examples.
- Avoid allowing genre or artist to stand in for a spatial judgment. Reviewers must not see metadata.

The sample should be selected using `annotations/pilot_sampling_plan.md` before listening labels are collected. That plan is authoritative for the 30-excerpt allocation and reviewer workload. No one artist or artist group should dominate. Keep all excerpts from the same artist/group in one eventual data split. The pilot is too small to support model training or performance claims.

### Rights and provenance gate

Before any excerpt is admitted, record:
- source and exact asset identifier in a restricted rights ledger;
- rights holder or licensor and the evidence supporting the permitted use;
- permitted purpose, territory, term, storage, reviewer access, and any redistribution restrictions;
- checksum, duration, sample rate, channel count, and excerpt boundaries;
- artist/group identity in a restricted split-control ledger, not in reviewer-facing material.

Do not use a recording merely because it is publicly streamable or downloadable. If rights evidence is incomplete, exclude it. Keep the rights ledger separate from blind annotation data. Do not commit audio, stems, or proprietary assets to the repository.

## 3. Reviewer protocol and blinding

Use three independent reviewers for every excerpt (90 independent annotations total). All reviewers receive identical playback conditions and separately randomized anonymous excerpt IDs.

Reviewers must be blind to:
- artist, title, genre, tags, album, and source platform;
- synthetic or Silver labels;
- construction settings, known pan positions, and intended examples;
- model predictions, feature values, and other reviewers' responses.

Normalize playback level consistently without altering stereo balance or applying spatial processing. Provide a brief headphone check and ask reviewers to use headphones in a quiet environment. Record playback device/headphone self-report as protocol metadata only; do not use it to alter labels.

Each reviewer completes the same independent annotation sheet. They may replay each excerpt, but must not discuss labels before submission. A shared double-annotated subset is not enough: all 30 excerpts receive three independent annotations. Each reviewer also receives six repeated excerpts under new anonymous IDs after at least seven days to assess intra-reviewer stability.

## 4. Annotation sheet

For each dimension, use the four-point ordinal scale defined in the reviewer guide (0–3), plus explicit `uncertain` and `not observable` states. The score is a perceptual strength judgment, not a physical unit.

Common response choices:
- **0–3:** use the dimension-specific anchors in `annotations/pilot_annotation_guide.md`.
- **Uncertain:** an impression exists, but evidence does not support a defensible score.
- **Not observable:** the excerpt does not provide enough evidence to judge the dimension.
- **Playback problem:** use only for a technical listening failure; exclude from perceptual scoring.
- **Playback problem:** use only for a technical listening failure; exclude from perceptual scoring.

For every nonzero rating, collect a short evidence note and optional time interval(s). Ask reviewers to describe what they heard, not how it was produced. “A layer seems left-biased” is acceptable; “the guitar was panned 30% left” is not. Do not force a score if the reviewer cannot distinguish a real cue from masking or arrangement.

### Dimension-specific anchors and counterexamples

| Dimension | What to judge | Anchor examples | Counterexamples / exclusions |
|---|---|---|---|
| Width | Perceived lateral spread or breadth of the audible image | A mix that consistently feels narrow, moderate, or broadly spread across the stereo field | A source simply being louder on one side is placement, not necessarily width. Reverb alone does not prove width. |
| Depth | Perceived near/far layering or front/back distance impression | A stable impression that one layer is foregrounded while another sits perceptually behind it | Loudness alone, brightness alone, or presumed room size is insufficient. Do not infer physical distance or venue. |
| Placement | Perceived lateral location of a salient source or layer | A source is consistently perceived left, center, or right | Do not estimate exact pan settings. A wide source spanning both sides is not a single point placement. |
| Movement | Perceived change in a source or image location over time | A layer audibly travels or shifts position during the excerpt | Vibrato, pitch bends, rhythmic repetition, changing loudness, or edits are not spatial movement unless location itself seems to change. |
| Ambience | Audible sense of surrounding space, reflections, or diffuse tail around sources | Clearly audible reverberant/diffuse energy that gives a spatial environment impression | Do not infer a real room, hall, plate, spring, or processing tool. A long decay alone does not identify its cause. |
| Source separation | Perceived ability to distinguish simultaneous layers as separate auditory objects | Two or more layers remain perceptually distinct rather than fused or masked | Do not identify instruments or stems unless obvious and relevant; separation is not the same as stereo width or lateral spacing. |

### Required per-dimension fields

For each of the six dimensions, record:
- ordinal score 0-3, or one explicit abstention state;
- confidence: low / medium / high;
- evidence note (one sentence);
- optional time interval(s);
- whether the judgment applies to the whole image or a particular audible layer.

Also collect one overall note for confusions or unusual playback conditions. Avoid free-form genre, mood, production-era, or equipment guesses.

## 5. Shared double-annotation and agreement review

All excerpts receive at least three independent annotations. Randomize excerpt order separately for each reviewer. Reinsert 6 excerpts under new anonymous IDs after a delay of at least seven days to measure within-reviewer stability.

Review the six dimensions separately; do not collapse them into one agreement score.

Report:
- ordinal agreement using weighted Krippendorff's alpha (or an equivalent ordinal-aware statistic);
- raw exact agreement and within-one-point agreement;
- per-class and abstention frequencies;
- pairwise reviewer distributions and confidence-stratified agreement;
- intra-reviewer repeat consistency;
- bootstrap intervals at the excerpt level, interpreted cautiously given the small sample.

Treat “unclear” and “not observable” as meaningful outcomes, not missing values to be silently imputed. Report their rates separately. Do not use a single kappa/alpha threshold as an automatic promotion rule. Inspect confusion patterns and evidence notes, especially width-vs-placement, depth-vs-ambience, and movement-vs-changing source content.

If agreement is low, revise definitions and anchors, then run a separately versioned calibration round. Do not adjudicate disagreements into a single “correct” label unless there is a clearly documented protocol reason. Preserve original independent judgments.

## 6. Data representation and taxonomy decision

Retain the six dimensions as separate observations during the pilot. Do not impose a single spatial taxonomy in advance.

Each annotation row should retain:
- anonymous excerpt ID and annotation protocol version;
- reviewer pseudonym;
- six independent scores and abstention states;
- confidence and evidence notes;
- time intervals;
- playback-problem flags.

Keep rights metadata, artist/group split identity, and any re-identification key outside the annotation table with restricted access.

After the pilot, consider a taxonomy only if the observations show stable, interpretable relationships across multiple reviewers and examples. A taxonomy must not erase uncertainty or force distinct dimensions into mutually exclusive categories. The default is to retain the multidimensional representation.

## 7. Decision gates

The pilot may proceed to a larger, rights-cleared data collection proposal only if:
1. Rights evidence is complete for every excerpt and reviewer access is permitted.
2. Reviewers can use the annotation sheet without repeated clarification.
3. Abstention choices are used meaningfully rather than avoided.
4. Agreement and confusion patterns are reported separately for all six dimensions.
5. Artist/group leakage can be prevented in any future split.
6. The results support a concrete revision or validation plan.

No model or feature promotion follows automatically from a successful pilot. Any later model evaluation requires artist/group-held-out recordings, independent human labels, uncertainty calibration, and dimension-specific acceptance criteria.

## 8. Explicit non-goals for this phase

- No bulk acquisition or scraping.
- No audio, stems, or proprietary recordings uploaded to external services.
- No feature extraction or training.
- No inference about exact panning, recording venue, tools, or production chain.
- No Resonate/shared-platform integration.
- No conversion of synthetic construction settings or DSP proxies into human Gold labels.

**Recommendation:** run this as a feasibility pilot with 30 rights-cleared excerpts, three independent reviewers per excerpt, six repeated excerpts per reviewer after at least seven days, and six separate perceptual dimensions. Keep observations multidimensional; decide whether a taxonomy is warranted only after inspecting agreement and confusion evidence.
