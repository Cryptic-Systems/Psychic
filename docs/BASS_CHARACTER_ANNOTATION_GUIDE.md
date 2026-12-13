# Psychic bass-character annotation guide

## Purpose and scope

This guide defines a repeatable human label for the existing five-class
whole-track bass-character target. Annotators describe the dominant audible
low-frequency behavior of the recording, not its genre, instrument identity,
mix quality, or personal preference. The label is a training target, not a
claim that the current feature extractor can identify individual instruments.

Listen to the full track where practical, using a reasonably neutral playback
chain. If only a segment is available, mark the example as partial in review
notes and do not treat it as equivalent to a full-track annotation. Do not use
filename, artist, album, genre tags, or model predictions to choose a label.

## Label definitions

- `deep_sub_dominant`: sustained or repeatedly prominent energy is concentrated
  in the deepest bass region (roughly 50–100 Hz) relative to upper bass
  (roughly 200–400 Hz). The low foundation is a defining audible characteristic.
- `upper_bass_dominant`: the bass body is more prominent in the upper-bass
  region than in deep sub. The recording's weight is carried mainly by punch,
  warmth, or upper-bass energy rather than a deep sub foundation.
- `transient_weighted`: low-frequency impact is dominated by short, strong
  attacks (for example, kick-like or plucked impacts) rather than sustained
  low-frequency energy. Use only when the transient character is clearly
  dominant across the recording.
- `broad_or_balanced`: low-frequency energy is comparatively broad or balanced
  across deep and upper bass, without a clear deep-sub, upper-bass, or
  transient-weighted dominance.
- `indeterminate`: the recording is too ambiguous, sparse, noisy, heavily
  masked, too short, or otherwise unsuitable for a confident choice among the
  other four classes. This is a valid label, not a catch-all for unfamiliar
  genres.

These are mutually exclusive dominant-character labels. Do not assign
multiple labels to one track.

## Annotation procedure

1. Confirm that the source is legally approved for the intended use and that
   its attribution and source URL are recorded.
2. Listen to the full track, noting whether low-frequency energy is sustained,
   concentrated in deep sub, concentrated in upper bass, or primarily
   transient.
3. Compare the dominant low-frequency behavior across representative sections.
   Do not let one isolated fill or single impact determine a whole-track label.
4. Select exactly one label using the definitions above. If evidence is weak,
   select `indeterminate`.
5. Record an opaque labeler ID, confidence from 0 to 1, and a short rationale
   in the annotation review record. Do not put personal names or user data in
   dataset IDs.
6. For the first production-quality corpus, obtain two independent labels per
   track. Resolve disagreements with a third reviewer; retain the original
   labels and adjudication outcome in the private review log. Only the
   adjudicated label enters the training manifest.
7. Periodically re-annotate a blinded sample to measure intra-annotator
   consistency. Report agreement by class; do not rely on overall agreement
   alone.

## Confidence scale

- `0.90–1.00`: dominant character is clear across the track.
- `0.75–0.89`: clear overall, with some competing or changing sections.
- `0.50–0.74`: plausible label but meaningful ambiguity; prioritize review.
- `0.00–0.49`: insufficient confidence; use `indeterminate` or send for
  adjudication rather than forcing a specific class.

Confidence is an annotator's evidence rating, not a calibrated probability.
The pipeline must preserve it and must not silently convert it into model
confidence.

## Dataset hygiene

- Keep track, artist, album, session, and near-duplicate family identities
  grouped into one `split_group_id` before splitting. Use opaque stable IDs.
- Never place related recordings or alternate masters in different splits.
- Keep the original source, exact license identifier, attribution, audio SHA-256,
  labeler, and confidence with each prepared record.
- CC0-1.0 and CC-BY-4.0 are the current automated allowlist. Check the actual
  asset's license and attribution terms; a dataset-level license statement is
  not sufficient evidence for every recording.
- Do not include non-commercial, no-derivatives, unknown, or unreviewed
  recordings in the training corpus.
- Keep raw audio outside the Git repository and restrict access according to
  the source terms.

## Known limitations

The current 19-value whole-track feature vector supports only this narrow
bass-character experiment. It is not sufficient for reliable genre,
production-style, instrument, or verse/chorus/drop labels. Those require
separate label definitions and appropriate temporal/audio features.
