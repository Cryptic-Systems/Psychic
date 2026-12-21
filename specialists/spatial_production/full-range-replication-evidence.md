# Spatial full-range movement replication comparison

## Scope

Three independently seeded synthetic mixed-condition datasets were evaluated over the full movement extent range [0, 0.22]. Each dataset has 300 train, 100 validation, and 100 untouched test scenes. Scene configurations/seeds do not overlap across partitions. The affine candidate is fitted on train, selected by validation MAE, and evaluated once on test. This is renderer-setting recovery only; it is not human movement perception or real-recording validation.

## Test results

| Dataset | Model | Selected feature | Test MAE | Test R² |
|---|---|---|---:|---:|
| Seed offset 0 (run 71) | Tiered ridge | — | 0.027152 | 0.733111 |
| Seed offset 0 (run 71) | Affine | pan_position_std | 0.027073 | 0.745827 |
| Seed offset 100000 (run 83) | Tiered ridge | — | 0.027947 | 0.736266 |
| Seed offset 100000 (run 83) | Affine | pan_position_std | 0.025921 | 0.740765 |
| Seed offset 200000 (run 83) | Tiered ridge | — | 0.026063 | 0.724065 |
| Seed offset 200000 (run 83) | Affine | pan_position_p90_p10_range | 0.027472 | 0.683230 |

The affine calibration is marginally better on two test sets and worse on the third. Its selected feature is also not stable across replications: pan-position standard deviation is selected twice, while the p90–p10 range is selected once. The ridge baseline's test MAE varies from 0.02606 to 0.02795; affine varies from 0.02592 to 0.02747. The small aggregate difference does not establish a robust winner.

## Decision

1. Keep tiered ridge as the reference estimator; do not replace it with the one-feature affine calibration.
2. Retain affine as a low-complexity research comparator only.
3. Do not select features or thresholds from the aggregate of test results. Each test partition remains a one-time evaluation.
4. Prioritize measurement support and mixture ambiguity diagnostics over additional regression complexity.
5. These metrics remain synthetic construction-setting recovery and must not be presented as perceptual accuracy.

## Verification

- Spatial Synthetic Gold/Silver Learning workflow run 83 completed successfully, including synthetic tests, standard benchmark, independent full-range replications, movement-region extrapolation, isolation, nuisance ablations, and metadata-only artifact retention.
- Broad CI run 1897 on commit `d2e9a4e34fb07099ba5bc5bece7a92d6a74d3234` passed Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation/tests, and model dataset contract validation. macOS was skipped by workflow configuration.
- Spatial Multi-source Ambiguity Probe run 1 completed successfully.
