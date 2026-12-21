# Spatial Specialist Decision Log

This log records research decisions and verified milestones for the Spatial Specialist. It is intentionally separate from model claims: synthetic renderer-setting recovery is not evidence of human perceptual accuracy.

## Operating decisions

- Work on `research/psychoacoustic-foundation`; do not merge to the default branch without explicit approval.
- Keep generated audio ephemeral in CI. Retain only metadata, split audits, and metrics; never upload rendered WAVs or raw audio corpora.
- Keep evidence provenance explicit: `synthetic_construction` is construction truth, `dsp_proxy` is an engineering proxy, and Human Gold means independently human-reviewed judgments. No Human Gold is currently present.
- Keep Silver/proxy examples training-only. Validation and test use construction truth and are not used to fit preprocessing, models, or choose candidates except validation-based model selection where predeclared.
- Never feed hidden generator settings or nuisance labels to an estimator. Strata may be used for audit reports only.
- Preserve uncertainty and abstention. Do not describe DSP proxies as perceptual labels or promote synthetic-only models as production/perceptual systems.

## Accomplishments

- Built a procedural synthetic scene pipeline, audio-only feature extraction, split auditing, and a tiered Gold/Silver experiment. Silver receives a lower effective weight and is excluded from validation/test.
- Added movement evidence diagnostics: energy gating, trajectory-shape summaries, bounded autocorrelation search, and explicit abstention when evidence is insufficient.
- Added per-split target distributions, feature/target correlations, and nuisance-group error reports. Fixed the audit pipeline so source and width strata survive into reports without becoming model inputs.
- Added a controlled movement-isolation experiment that fixes source recipe/seed, level, duration, starting pan, stereo width, and other nuisance settings while holding out a higher movement region.
- Added train/validation-only one-feature affine calibration, frozen transfer evaluation, mixed-condition recalibration, and one-factor nuisance ablations.
- Added a condition-aware interaction candidate using audio-derived context features only, with ridge strength selected on validation and one untouched test evaluation.

## Evidence and decisions

### Movement extrapolation and controlled isolation

- The mixed-condition movement-region holdout exposed severe extrapolation failure for the existing ridge baseline (movement target test R² approximately -23.9 in the recorded feature-schema 0.4.0 experiment).
- In controlled single-source movement isolation, a one-feature affine calibration using `pan_position_p90_p10_range` achieved test MAE approximately 0.0000024 and R² approximately 0.99999997 on synthetic renderer settings. The matched ridge baseline was much worse (MAE approximately 0.0130; R² approximately 0.256).
- Decision: this near-perfect isolated mapping is condition-specific evidence, not a general movement estimator. It is not to be deployed as a universal estimator.

### Frozen transfer and mixed recalibration

- Applying the frozen isolation calibration to mixed-condition scenes failed (test MAE approximately 0.0474; R² approximately -14.62).
- Recalibrating on mixed-condition training data and selecting on validation did not solve the mixed-condition higher-range holdout (test MAE approximately 0.0452; R² approximately -14.60).
- Decision: do not reuse the isolation mapping across source/spatial conditions; a single global affine calibration is not adequate.

### One-factor nuisance ablations

Each experiment varied one nuisance dimension while retaining the movement-region holdout and fixed other settings:

- Starting placement pan: affine calibration test MAE approximately 0.0000041; R² approximately 0.99999984. Starting pan alone did not materially break the proxy in this setup.
- Stereo width: test MAE approximately 0.0194; R² approximately -1.73. Width variation materially weakened the relationship.
- Source kind: test MAE approximately 0.0457; R² approximately -18.20. Source-character variation caused the largest degradation.
- Decision: source-content variation is the strongest tested confound, with stereo width also important. The next measurement investment should characterize source content and measurement reliability, rather than rely on pan excursion alone.

### Condition-aware interaction experiment (workflow run 63)

- Dataset: mixed-condition movement-region holdout; 300 train, 100 validation, 100 untouched test scenes.
- Global audio-feature ridge: test MAE 0.03799; R² -9.38.
- Condition-aware ridge with predeclared pan-trajectory × acoustic-context interactions: test MAE 0.04414; R² -12.19.
- The interaction model was approximately 16% worse on test MAE than the global baseline. Both models failed the predeclared gates (at least 25% MAE improvement, non-negative test R², and no substantial subgroup degradation). The condition-aware model was worse in every reported source-kind and stereo-width subgroup.
- No generator settings or condition metadata were used as model inputs. Subgroup labels were audit-only.
- Decision: stop expanding this interaction-regression approach. Do not add more interactions or tune repeatedly against this holdout. The result does not justify promotion.

## Next research direction

1. Improve source-content descriptors (e.g. bounded transient/periodicity/texture measurements) and verify their stability under level, width, and mixtures.
2. Add explicit measurement-quality and ambiguity indicators so the system can abstain when movement evidence is confounded.
3. Design new held-out synthetic tests around source-content/width combinations before fitting another candidate; keep the current holdout as a reported benchmark, not a repeated tuning target.
4. Obtain rights-cleared recordings with independent human-reviewed spatial judgments. Preserve separate human-Gold provenance and grouped splits; do not treat renderer settings or DSP proxies as human labels.
5. Only after those gates, consider a bounded condition-aware model comparison. Require a fresh untouched test set and compare against the current frozen baselines.

## Verification status at this log entry

- Spatial Synthetic Gold/Silver Learning workflow run 63 on commit `d69636410d14d579b69b88fcbf5298ae3feca0ab`: successful, including the full Spatial synthetic test suite and all experiment/report steps.
- The broad CI run associated with that commit was cancelled; it is **not** recorded as green. A clean, non-cancelled CI run is still required before treating the branch as fully verified.

### Source-content feature schema 0.5.0 (in progress)

- Added six audio-derived descriptors to the feature schema: zero-crossing rate, crest factor, RMS-envelope coefficient of variation, transient ratio, coarse spectral flatness, and coarse spectral centroid.
- The descriptors are computed from fixed 256-sample frames and a fixed set of 12 Goertzel frequency probes. They inspect rendered audio only; generator metadata and source-kind labels are not estimator inputs.
- Updated the feature schema identifier to 0.5.0 and added finite/range/schema tests. The Spatial synthetic test-suite step passed in workflow run 67.
- Interpretation boundary: these are coarse source-character engineering proxies, not source identities, perceptual labels, or a validated source classifier. The spectral summary is deliberately coarse and should not be mistaken for a full-band spectrum or psychoacoustic masking model.
- Decision: do not train or promote a new movement estimator merely because the feature schema expanded. First complete the 0.5.0 benchmark, inspect feature stability and subgroup behaviour, and compare against the frozen 0.4.0 baseline on identical splits. Keep all new results metadata-only.

- Follow-up test coverage added after that run: a controlled harmonic-versus-noise comparison checks that zero-crossing rate and coarse spectral flatness respond in the expected direction, and a repeat-render test checks deterministic feature output. These latest test edits have not yet been executed in a fresh CI run; they are not marked verified.

### Source-content feature schema 0.5.0 benchmark (workflow run 68)

- The 0.5.0 feature schema completed the synthetic Spatial workflow on commit `c90368d6b5ff3cc34904e4e874a2063611b3a0d4`; the workflow's Spatial synthetic test suite and benchmark/report steps succeeded.
- On the ordinary mixed-scene test split, movement-setting recovery was MAE 0.02715 and R² 0.7331. The prior 0.4.0 ordinary-split movement R² was approximately 0.7112: a modest improvement, not a step-change.
- On the untouched higher-movement mixed-condition holdout, movement-setting recovery remained poor: MAE 0.06919 and R² -23.4136. The prior 0.4.0 result was approximately MAE 0.06985 and R² -23.9143. The small change does not solve extrapolation.
- On the 0.5.0 movement-holdout test split, source-content descriptor correlations with the movement construction target were weak: crest factor about +0.190, RMS-envelope CV +0.151, transient ratio +0.156, while zero-crossing rate +0.036, spectral flatness +0.038, and centroid +0.039. These are correlations, not causal evidence or source labels.
- The result supports a narrow conclusion: content descriptors add modest value in the ordinary synthetic regime but do not restore movement observability in the harder mixed-condition extrapolation regime. The current feature set is not sufficient for reliable movement estimation there.
- Decision: do not train another condition-aware regressor from schema 0.5.0 on the same failed holdout. Keep the new descriptors as diagnostic inputs; next isolate whether content descriptors remain stable under level variation and characterize ambiguity under source mixtures/width before proposing any estimator. Use a fresh test split for any future model comparison.
- A further test was added after workflow run 68 to check descriptor stability across a controlled source-level change. It remains pending a fresh CI execution and is not covered by run 68.

### Full-range movement coverage (workflow run 68; reconfirmed by run 70)

- The ordinary mixed-nuisance parameter sweep already samples movement extent across [0.0, 0.22] independently in train, validation, and test. It uses 300/100/100 scenes, 500 unique configuration signatures and render seeds, and zero cross-split overlap. Thus this is an in-range generalization test, unlike the deliberate movement-region extrapolation split.
- With feature schema 0.5.0, the full-range tiered ridge achieved movement-setting test MAE 0.02715 and R² 0.73311. Its validation R² was 0.68625. The untouched test movement targets ranged from 0.000226 to 0.219371.
- On the same feature schema, the deliberate higher-movement holdout achieved MAE 0.06919 and R² -23.41359. This large difference supports the conclusion that withholding the upper movement range was a major cause of the catastrophic score. It does not establish that coverage is the only cause or that the model is perceptually accurate.
- Test subgroup results on the full-range split were positive across the reported source-kind and stereo-width groups, but percussive sources were harder (R² 0.594) than harmonic/noise (R² about 0.833). This remains a synthetic, single-source renderer benchmark.
- Decision: treat full-range training as the correct primary evaluation for the intended operating domain; retain the region holdout as a separate extrapolation stress test, not as the primary score.

### Full-range affine calibration follow-up (workflow update pending)

- Added a predeclared one-feature affine calibration run to the full-range mixed-nuisance dataset. It fits on train, selects among the existing candidates by validation MAE, and evaluates the selected candidate once on untouched test.
- This will compare a simple movement-specific calibration with the existing tiered ridge under identical full-range scene splits. No generator settings or nuisance labels are estimator inputs.
- The calibration result is pending the next successful Spatial workflow run. The current branch has not yet been verified after this workflow change.

### Full-range movement model comparison (workflow run 71)

- The ordinary mixed-nuisance sweep samples movement extent across [0.0, 0.22] in all partitions, with 300 train, 100 validation, and 100 untouched test scenes. The split audit confirms 500 unique configurations/seeds and zero cross-split overlap.
- Feature schema 0.5.0 tiered ridge: test MAE 0.0271521, RMSE 0.0345363, R² 0.733111.
- The predeclared one-feature affine calibration selected `pan_position_std` using validation MAE only. On the untouched test it achieved MAE 0.0270734, RMSE 0.0337035, R² 0.745827. Its validation MAE was 0.0260968 and R² 0.672736.
- The affine calibration is only marginally better than ridge on this split (MAE improvement about 0.3%, R² improvement about 0.013). Do not call this a breakthrough; it is a second viable baseline with comparable performance.
- The result confirms useful in-range synthetic renderer-setting recovery and reinforces that the catastrophic region-holdout score is an extrapolation-specific stress result. It does not show the model can extrapolate or infer human-perceived movement.
- Decision: keep both baselines; run independent full-range seed replications before choosing one or increasing model complexity.

### Independent full-range seed replications (workflow run 75)

- Added and verified non-negative `--seed-offset` support in the parameter sweep. Offsets are reflected in split-seed audit metadata; tests verify reproducibility at a fixed offset, separation from default configurations, and unchanged default seed mapping.
- Ran two independent full-range replications at offsets 100000 and 200000. Each uses 300 train, 100 validation, and 100 untouched test scenes, spans movement [0.0, 0.22] in every split, and reports zero cross-split configuration and render-seed overlap.
- Tiered ridge movement test results:
  - Default seeds: MAE 0.0271521, RMSE 0.0345363, R² 0.733111.
  - Offset 100000: MAE 0.0279466, RMSE 0.0345605, R² 0.736266.
  - Offset 200000: MAE 0.0260630, RMSE 0.0334360, R² 0.724065.
- Validation-selected affine calibration:
  - Default seeds selected `pan_position_std`: MAE 0.0270734, R² 0.745827.
  - Offset 100000 selected `pan_position_std`: MAE 0.0259205, R² 0.740765.
  - Offset 200000 selected `pan_position_p90_p10_range`: MAE 0.0274720, R² 0.683230.
- The affine candidate wins test MAE by a negligible margin on the default split and by a modest margin on offset 100000, but loses on offset 200000. Candidate selection also changes across replications. Decision: do not replace the ridge baseline with affine calibration; retain ridge as the stable reference and keep affine as a comparison baseline only. Do not add model complexity based on these results.
- Artifact inspection confirms the run retained only aggregate split audits and metric JSON reports. No WAV files, per-scene generator sidecars, manifests, or feature matrices were included.

### Verification status (commit 88e9de259ab2f2a3635122b3ab2ad246c7e432c9)

- Spatial Synthetic Gold/Silver Learning workflow run 75 completed successfully, including the full Spatial synthetic tests, default full-range benchmark, both independent replications, movement holdout/isolation diagnostics, and metadata-only report steps.
- Broad CI run 1883 on this exact commit passed Linux build/tests, Windows build/tests, Android NDK build, Flutter FFI validation/tests, and model dataset contract validation. macOS was skipped by workflow configuration; it is not counted as a pass.
- This is a verified research-branch checkpoint only. No production promotion or merge is implied.
