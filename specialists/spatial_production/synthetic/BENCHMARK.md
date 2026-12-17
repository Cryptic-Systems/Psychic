# Synthetic benchmark catalogue

This directory contains the deterministic renderer and versioned scenario catalogue.

## Run

From this directory:

```bash
python -m unittest -v
python benchmark.py --manifest-only --output-dir /tmp/psychic-spatial
python benchmark.py --output-dir /tmp/psychic-spatial
```

The catalogue defines 20 scenarios: paired width, placement, movement, ambience, depth-proxy, and source-count cases; deliberate counterexamples; independent source-position and source-motion cases; and a mixed harmonic/percussive/noise scene. The default run renders WAVs and a JSONL manifest under /tmp. Do not commit or upload generated audio.

## Split policy and current limitation

Seeds 101, 202, and 303 are assigned wholly to train, validation, and test respectively. This prevents seed overlap between splits. Multiple procedural source families now exist, but the current split policy is still seed-based, not source-recipe-held-out. It does not establish generalization to unseen source families. The manifest marks recipe holdout as not implemented.

## Interpretation

The depth-proxy pair varies direct-to-generated-reverb balance while holding decay fixed. It is a controlled signal transformation, not a physical-distance label. Source-count cases measure known mixture construction, not perceptual separation quality.

The DSP probe reports M/S side-to-mid energy, inter-channel correlation, channel balance, and windowed ILD. It explicitly abstains from depth, ambience, and source-separation conclusions. None of these measurements are human perceptual labels.

## Next

Add controlled spectral overlap/masking and source-reference exports. Implement recipe-held-out evaluation, validate measurements against construction parameters, and characterize failure modes before attempting any learned model.
