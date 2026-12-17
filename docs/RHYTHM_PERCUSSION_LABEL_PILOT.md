# Rhythm and Percussion Specialist — Label Pilot Guide

**Status:** pilot protocol, taxonomy version `rhythm-percussion-v0.1`  
**Scope:** perceptual character of the rhythmic/percussive layer. This is not a genre classifier, beat tracker, transcription system, or bass classifier.

## 1. What the reviewer should judge

Judge which rhythmic/percussive element most strongly shapes the groove and listener's attention across the reviewed excerpt. Consider prominence, repetition, attack, density, and role in the groove. Do not label from artist, track title, genre, playlist, or metadata.

Use a consistent excerpt that contains enough of the groove to make a judgement. If the reviewed excerpt does not represent the track or lacks enough rhythmic evidence, use `indeterminate` and explain why.

## 2. Primary label taxonomy

Exactly one primary label is assigned per reviewed excerpt in v0.1.

### `kick_dominant`

Use when the kick drum or kick-like low-frequency rhythmic pulse is the most salient organizing force in the groove.

Include:
- Repeated kick patterns that strongly define the pulse.
- Prominent kick attacks that lead the rhythmic feel.
- Electronic or acoustic kick-like pulses when their rhythmic role is clear.

Do not use merely because the recording has strong bass or sub-bass. The judgement is about a kick-like rhythmic event, not bass tone or sustained low-frequency energy.

### `snare_backbeat_dominant`

Use when snare, clap, rimshot, or a clearly snare-like backbeat is the most salient rhythmic anchor.

Include:
- Strong repeated backbeat accents.
- Snare/clap attacks that define the groove more than the kick or other percussion.
- Clear half-time or double-time backbeat emphasis.

Do not use just because a snare is audible. It must be a leading character of the groove.

### `percussion_dense`

Use when a busy, layered, or high-event-rate percussion texture is the defining rhythmic character.

Include:
- Prominent hats, shakers, rides, cymbals, hand percussion, or layered auxiliary percussion.
- Dense interlocking percussion patterns.
- Frequent transient events that create the groove's texture.

Do not use merely because the arrangement is loud, distorted, or has many instruments. The density must be specifically rhythmic/percussive.

### `rhythm_balanced`

Use when rhythmic character is clear, but no single kick, snare/backbeat, or dense-percussion role dominates.

Include:
- Kick and backbeat with comparable prominence.
- A steady groove with restrained or evenly balanced percussion.
- Rhythmic layers that work together without one defining the excerpt.

Do not use as a fallback for uncertainty. If the rhythm cannot be judged reliably, use `indeterminate`.

### `indeterminate`

Use when the excerpt is too short, masked, ambiguous, structurally atypical, or otherwise insufficient to make a reliable primary classification.

This label is retained in the human-review corpus for audit and future taxonomy work. It is excluded from classifier fitting and class-based validation/test metrics.

## 3. Optional secondary observations

These are descriptive attributes, not additional primary classes. They can be recorded when clearly audible:

- `swing_feel`: straight / swung / mixed / unclear
- `pulse_clarity`: strong / moderate / weak
- `percussion_density`: sparse / moderate / dense
- `transient_sharpness`: soft / mixed / sharp
- `human_vs_programmed`: acoustic_or_human / electronic_or_programmed / hybrid / unclear
- `tempo_impression`: slow / moderate / fast / unclear

Do not infer exact BPM, meter, instrument identity, or production technique from weak evidence. These attributes are optional and must not override the primary label.

## 4. Review procedure

1. Listen to the full available excerpt once without looking at metadata.
2. Listen again while focusing on the rhythmic layer, not bass tone or melody.
3. Select one primary label using the definitions above.
4. Add a short evidence note describing what dominates (for example, "repeated kick pulse anchors the groove").
5. Set confidence: `high`, `medium`, or `low`.
6. Use `indeterminate` for low-evidence cases rather than guessing.
7. If uncertain between two labels, note both candidates in the evidence note and use `indeterminate` unless one clearly dominates.

For a pilot, include diverse rhythmic styles and arrangements, but do not use genre as a label shortcut. Keep reviewers blinded to any silver suggestion or model prediction.

## 5. Suggested pilot size and review design

Start with 24–40 excerpts selected for variety in rhythmic texture, recording quality, and arrangement. This is a taxonomy/usability pilot, not a training set and not a claim of statistical representativeness.

- Aim for at least 4–8 clear examples of each primary bass-independent rhythm category where available.
- Include ambiguous and low-evidence examples to test the `indeterminate` boundary.
- Re-review a small subset after a gap to check intra-reviewer consistency.
- If a second reviewer becomes available, independently label a shared subset before discussion and record disagreements.
- Revise definitions when repeated disagreements expose an unclear boundary; increment taxonomy version when definitions change.

Do not train a classifier from this pilot alone. The production training gate remains at least five human-gold training examples per required class, with artist-grouped splits and gold-only validation/test evaluation. More evidence will be needed for credible generalization.

## 6. Annotation record contract

Each review should preserve:

- `specialist_id = rhythm_percussion`
- `taxonomy_version = rhythm-percussion-v0.1`
- stable `record_id`, track ID, artist identity, normalized artist key
- source page URL and verified track-level licence evidence
- excerpt start/end or other reproducible excerpt locator
- primary label and optional secondary observations
- evidence note, confidence, reviewer ID, review timestamp
- label origin (`human_gold` or `silver`); reviewer-confirmed labels are gold only after provenance and schema validation
- artist-group split and deduplication keys

Never put raw audio in the dataset repository. Preserve only approved metadata, derived features, review records, and provenance.

## 7. Pilot acceptance criteria

The taxonomy is ready for feature implementation when:

- A reviewer can distinguish the four determinate classes using the written definitions.
- The `kick_dominant` definition is consistently distinguished from sustained bass energy.
- The `percussion_dense` definition is not used as a generic "busy mix" label.
- Ambiguous examples are confidently routed to `indeterminate`.
- Review records can be exported and validated without losing provenance or taxonomy version.
- Any taxonomy changes are documented before collecting a larger corpus.

## 8. Safeguards

- Do not derive primary labels from genre, artist, title, or platform tags.
- Do not merge this specialist's labels into the bass taxonomy.
- Silver labels never satisfy gold training gates and are never automatically promoted.
- Keep artist-grouped splits to prevent leakage.
- Require verified licence evidence before accepted records enter the learning corpus.
- No raw-audio uploads and no Resonate playback/EQ integration.
