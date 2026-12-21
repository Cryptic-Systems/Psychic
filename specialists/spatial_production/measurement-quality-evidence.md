# Spatial measurement-quality audit evidence

## Experiment

- Workflow: Spatial Measurement Quality Audit run 3.
- Commit tested: `5fd9c5259faba8c333db2a924b89fa253ee83d4a`.
- Dataset: 500 procedural single-source scenes; 300 train, 100 validation, 100 test.
- Rendered WAVs remained in the runner's temporary directory. The artifact contains only one aggregate JSON report.
- Unit tests passed, including coverage accounting, bounded trajectory span, report-only grouping, and path traversal rejection.
- No quality thresholds were calibrated. These values are descriptive support indicators, not perceptual confidence scores or model inputs.

## Findings

| Group | Scenes | Median valid-window fraction | 5th percentile | Median valid trajectory span |
|---|---:|---:|---:|---:|
| All | 500 | 0.9565 | 0.3636 | 0.9923 |
| Harmonic | 178 | 1.0000 | 0.9444 | 1.0000 |
| Noise | 159 | 1.0000 | 0.9412 | 1.0000 |
| Percussive | 163 | 0.4286 | 0.3478 | 0.4391 |

All 500 scenes met the current mechanical minimum of three valid windows. That minimum is not a sufficient quality criterion: percussive scenes typically provide valid ILD support for less than half of the scene, despite passing the three-window check.

The median valid-window RMS p95/p05 range was 27.48 dB for percussive scenes, compared with 12.32 dB for harmonic and 14.10 dB for noise scenes. This is consistent with the generator's decaying percussive envelope and explains why the relative-energy gate removes much more of those trajectories.

Split-level summaries are broadly similar, so the effect is not isolated to one partition. Stereo-width and source-level bands show less separation than source recipe in this particular sweep.

## Decision

1. Do not use the current three-valid-window rule as a calibrated reliability gate.
2. Preserve quality indicators as report-only diagnostics. Do not feed them into the estimator or use arbitrary cutoffs to suppress predictions.
3. Next, test whether movement-setting residuals increase as valid-window coverage falls, using a predeclared analysis and untouched test scenes. This can establish synthetic association, not perceptual confidence.
4. Keep source recipe, width, and level strata out of model inputs. They may be used only for audit and subgroup analysis.
5. Add controlled multi-source and width counterfactuals before proposing another movement model.

## Verification

- Spatial Measurement Quality Audit run 3: successful, including unit tests, rendering, report generation, and metadata-only artifact upload.
- Broad CI run 1892 on commit `5fd9c5259faba8c333db2a924b89fa253ee83d4a`: Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation/tests, and model dataset contract validation all passed. macOS was skipped by workflow configuration and is not counted as a pass.
- The subsequent multi-source ambiguity probe workflow run 1 also succeeded, including its tests and metadata-only report.
- Spatial Synthetic Gold/Silver Learning run 80 and the newer run 83 were still running when this note was updated. Broad CI run 1897 was also running on the newer multi-source test commit. Do not treat those later commits as fully verified until their runs complete.
