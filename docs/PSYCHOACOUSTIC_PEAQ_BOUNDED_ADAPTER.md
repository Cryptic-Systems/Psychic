# Bounded PEAQ-Style Adapter — Research Test Target

Status: fixed-capacity research adapter only. It is not a normative BS.1387 implementation and has not been perceptually validated.

## Scope

- Uses the typed model-neutral spreading contract and requires an explicit PEAQ calibrated-energy domain, PEAQ Bark mapping, supported level/frequency ranges, valid source observations, and a matching calibration-profile identity.
- Computes the PEAQ-style level-dependent spreading matrix, finite-grid per-masker unit-area normalization, and 0.4-power multi-masker excitation with the unit-energy target normalization used by the separate vector reference.
- Uses fixed-capacity std::array storage and performs no dynamic allocation or I/O in the adapter.
- Lives under tests/, is not linked into dsp_engine, and is not connected to audio callbacks or playback.

## Numerical verification

The test harness compares every active matrix coefficient and every excitation value against the existing independent vector-based PEAQ-style reference for three deterministic energy profiles. It also verifies fail-closed behaviour for calibration-identity mismatch, invalid source observation, Bark-mapping mismatch, and irregular grid geometry. Test-side vectors are used only to call the independent reference.

The adapter uses the finite supplied target grid and the same discrete Bark-step area convention as the reference. Agreement verifies implementation consistency for that convention; it does not validate the psychoacoustic model against listeners or a normative reference executable.

## Important limitations

- The current fixture is synthetic quarter-Bark spacing, not a claim to implement the normative PEAQ Basic or Advanced band grid.
- calibration_profile_id and CalibrationEvidenceStatus are caller-supplied contract fields, not an unforgeable proof. A future runtime adapter must bind to an opaque validation receipt or immutable validated calibration snapshot plus current route/configuration identity.
- Fixed memory and no allocation do not establish callback suitability, bounded execution time, lock freedom, thread safety, or safe snapshot lifetime. Keep it offline/worker-side until those are separately designed and measured.
- It does not implement PEAQ calibration/loudness, outer/middle-ear weighting, internal noise, FFT ear-band analysis, masking index, objective difference model, or full BS.1387.

## Test

psychoacoustic_peaq_bounded_adapter_tests is a research-only CTest target. It is deliberately not linked to dsp_engine.
