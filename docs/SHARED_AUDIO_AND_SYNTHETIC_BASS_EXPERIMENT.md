# Shared-audio weak-supervision and synthetic bass probe

This research branch adds two isolated experiments.

## Shared feature adapter

`merge_shared_unlabelled_features.py` appends the extracted shared-audio JSONL
to an existing silver-first corpus. It validates IDs, licenses, feature shape,
and artist/split-group boundaries. Added rows remain explicitly unlabelled;
the native heuristic is retained only as a correlated diagnostic. The adapter
does not create silver or gold labels.

Run:
```sh
python tools/model_training/merge_shared_unlabelled_features.py BASE.jsonl FEATURES.jsonl \
  --output combined.jsonl --report merge-report.json
```

The combined file can be passed to `bass_weak_supervision.py` to audit
coverage and abstentions. Without an independent metadata evidence family,
signal-only rows must not become consensus training labels.

## Controlled synthetic probe

`synthetic_bass_classifier_probe.py` generates four controlled recipe
families, runs the unchanged native extractor, and reports its agreement and
coverage against the known synthesis recipe. It does not alter the generator,
DSP runtime, production model, or real-audio corpus.

Run:
```sh
python tools/model_training/synthetic_bass_classifier_probe.py \
  --extractor build/tools/model_training/psychic_extract_track_features \
  --output synthetic-bass-probe.json
```

The four recipe labels are experimental targets, not human-reviewed real-audio
ground truth. Results must be followed by evaluation on independently labelled
real recordings before any deployment decision.
