# Synthetic benchmark catalogue

This directory extends the first deterministic renderer with a versioned scenario catalogue.

## Run

From this directory:

```bash
python -m unittest -v
python benchmark.py --manifest-only --output-dir /tmp/psychic-spatial
python benchmark.py --output-dir /tmp/psychic-spatial
```

The catalogue currently defines paired width, placement, movement, ambience, depth-proxy, and source-count cases, plus deliberate counterexamples. The default run renders WAVs and a JSONL manifest under /tmp. Do not commit or upload generated audio.

## Split policy and current limitation

Seeds 101, 202, and 303 are assigned wholly to train, validation, and test respectively. This prevents seed overlap between splits. The renderer currently uses one procedural source recipe, so these are seed-held-out splits only; they do not establish generalization to unseen source families. The manifest states this explicitly.

The depth-proxy pair varies direct-to-generated-reverb balance while holding decay fixed. It is a controlled signal transformation, not a physical-distance label. Source-count cases measure known mixture construction, not perceptual separation quality.

## Next

Add genuinely distinct source recipes, per-source independent placement/movement, overlap and masking controls, then split by both recipe family and seed. Add DSP measurements only after the benchmark's signal transformations and invariants are tested.
