# Psychic bass-character annotation and independent-audit guide

## Updated purpose

The primary operational classification path is now acoustic-first and
rule-based, specified in `docs/ACOUSTIC_FIRST_BASS_CLASSIFICATION.md`.
This guide no longer defines human listening as the default way to label every
training recording.

Human annotation is retained for **independent gold evaluation, blinded
auditing, disagreement analysis and adjudication**. It must not be used to
silently override measured evidence or to teach the classifier subjective
genre conventions.

## Five outcomes

The operational taxonomy remains:

- `deep_sub_dominant`
- `upper_bass_dominant`
- `transient_weighted`
- `broad_or_balanced`
- `indeterminate`

These names describe dominant whole-track bass character, not instrument
identity, genre, artistic quality or listener preference. The four named
classes are operational categories whose measurement boundaries are still
being calibrated. In particular, the current 50/100 Hz bands are only a coarse
proxy and must not be described as a direct measurement of the entire
20–60 Hz sub-bass region.

## Blinded gold-set protocol

1. Select licensed, diverse recordings before looking at classifier outputs.
2. Give annotators the same playback and scope instructions, but hide all
   machine predictions, rule scores, feature plots and metadata that could
   reveal a predicted class.
3. Ask at least two independent annotators to assign one of the four classes
   or `indeterminate`, with a concise evidence rationale.
4. Preserve each original annotation. Adjudicate disagreements with a third
   reviewer and record the adjudicated result separately.
5. Keep the gold set access-controlled and frozen before model/threshold
   selection. Do not use the held-out test portion to tune acoustic rules.
6. Report agreement by class and disagreement patterns. Human agreement is a
   measurement of annotation consistency, not proof that a subjective label
   is acoustically correct.
7. Compare the rule classifier with the adjudicated gold set. Retain cases
   where human and machine disagree for targeted investigation; do not
   automatically change the machine label to match the majority.

## Rule-generated silver labels

Rule-generated classifications may be stored as silver/provisional targets
only when the record includes:

- classifier and rule-set version;
- complete acoustic measurement vector and schema version;
- winning class, competing class scores or margins;
- confidence score and explicit evidence flags;
- abstention reason, where applicable;
- audio hash, source, exact license and attribution;
- artist/album/recording-family split group.

A silver label is not gold, and a rule score is not a calibrated probability.
Never train and evaluate on labels produced by the same rule set and then
present the result as independent accuracy. Such a run measures rule
distillation only.

## Dataset hygiene

- Keep track, artist, album, session and near-duplicate families in one
  `split_group_id` before splitting.
- Keep all versions of the same recording in one split.
- Preserve source, exact license, attribution and audio SHA-256.
- The current automated allowlist is CC0-1.0 and CC-BY-4.0, with complete
  attribution required for CC-BY.
- Keep raw audio outside Git and respect source access terms.
- Never allow synthetic recipe labels into the real-audio gold or silver
  corpus. Synthetic signals are controlled engineering fixtures only.

## Confidence and abstention

Classifier confidence must be calibrated against independent data before it is
interpreted as a probability. Low evidence, conflicting profiles, unsupported
frequency resolution or out-of-distribution measurements must yield
`indeterminate` or explicit abstention, not a forced class.

Human annotator confidence remains a separate field and must never be copied
into machine confidence.

## Known limitations

The current 19-value whole-track feature vector is a compact model input, not
a complete acoustic description. The existing classifier uses coarse
50/100/200/400 Hz prominence bands and crest statistics. Dedicated low-frequency
band measurements, temporal envelope/attack/decay features, and tests across
different mastering levels and genres are required before claiming robust
four-way classification.
