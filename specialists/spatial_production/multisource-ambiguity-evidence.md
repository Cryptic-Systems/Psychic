# Spatial multi-source ILD ambiguity evidence

## Experiment

- Workflow: Spatial Multi-source Ambiguity Probe run 1.
- Commit: `d2e9a4e34fb07099ba5bc5bece7a92d6a74d3234`.
- 5 controlled scene families × 12 independent procedural seeds = 60 scenes.
- Every scene contains one harmonic and one noise source. Construction pan offsets and movement extents are explicit and kept out of any estimator; no estimator is fitted.
- Rendered WAVs and sidecars remain local to the runner. The retained artifact is one aggregate JSON report.
- Unit tests passed before the 60-scene probe.

## Key observations

Mean audio-derived broadband pan-trajectory metrics:

| Synthetic condition | Source movement extents | Pan-position std | P90–P10 pan range | Total variation |
|---|---|---:|---:|---:|
| Co-located, static | [0, 0] | 0.00000 | 0.00000 | 0.00000 |
| Separated, static | [0, 0] | 0.04088 | 0.10687 | 1.28857 |
| Separated, one moving | [0.15, 0] | 0.04779 | 0.12846 | 0.73604 |
| Separated, both moving | [0.15, 0.15] | 0.05544 | 0.14675 | 0.73830 |
| Separated, static + wide transform | [0, 0] | 0.04467 | 0.11657 | 1.40840 |

The separated-static mixture produces non-zero movement-like broadband ILD statistics despite both sources having zero movement. Its mean total variation is greater than either moving condition. This is a direct counterexample to treating aggregate broadband ILD trajectory variation as a source-independent movement measure.

The effect is expected from mixing two different source envelopes/spectra at different static pans: their relative energy changes over time, changing the mixture's left/right balance even though neither source moves. The wider transform also changes the proxy. The co-located control remains at zero in this controlled generator case.

All scenes had full valid-window coverage in this experiment, so the ambiguity is not explained by low-energy rejection. It is a source-mixture/content confound.

## Decision

1. Do not interpret broadband ILD trajectory variance, range, or total variation as source movement in a multi-source scene.
2. Preserve a distinct state for mixture ambiguity/overlapping spatial evidence. A single aggregate trajectory may represent changing source dominance rather than a moving source.
3. Do not attempt to solve this by adding the known source count, recipe, pan offsets, or movement settings as model inputs.
4. Next experiments should vary relative source levels, spectral overlap, source recipes, and independent movement trajectories; use per-source references only as synthetic construction diagnostics, never as a substitute for perceptual labels.
5. Keep source separation, source tracking, and perceptual movement claims abstaining until there is independently validated evidence.

## Verification

- Multi-source ambiguity workflow run 1 succeeded, including tests, rendering, report generation, and metadata-only artifact upload.
- The probe is a controlled synthetic counterexample, not evidence of real-scene perceptual performance.
