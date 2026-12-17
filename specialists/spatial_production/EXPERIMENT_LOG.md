# Spatial synthetic experiment log

## Run 001 — initial renderer-setting ridge baseline

- **GitHub Actions run:** [50069200067](https://github.com/Cryptic-Systems/Psychic/actions/runs/50069200067)
- **Code commit:** `88d5daf3a2803536b7ef707fd69fa49a4381a86e`
- **Run status:** completed successfully
- **Scenes:** 500 total — 300 train, 100 validation, 100 test
- **Renderer:** original single-source synthetic scenes; WAVs existed only in the temporary runner
- **Features:** eight audio-derived scalar measurements from the stereo signal
- **Model:** standardized ridge regression, fixed `lambda=1.0`
- **Comparison:** constant train-mean predictor
- **Persisted outputs:** aggregate metrics in workflow logs only; no WAVs, stems, feature corpus, or model weights retained

### Held-out metrics

| Synthetic construction target | Split | Ridge MAE | Ridge RMSE | Ridge R² | MAE improvement vs constant |
| --- | --- | ---: | ---: | ---: | ---: |
| Base pan setting | Validation | 0.0860 | 0.1112 | 0.9317 | +0.2779 |
| Base pan setting | Test | 0.0775 | 0.0971 | 0.9308 | +0.2480 |
| Movement extent setting | Validation | 0.0523 | 0.0627 | 0.0174 | +0.0020 |
| Movement extent setting | Test | 0.0598 | 0.0693 | -0.0748 | -0.0012 |
| Synthetic width-transform setting | Validation | 0.1672 | 0.1986 | 0.4645 | +0.0742 |
| Synthetic width-transform setting | Test | 0.1619 | 0.1906 | 0.4506 | +0.0669 |

MAE improvements are constant-baseline MAE minus ridge MAE; positive values favor ridge. Targets use their declared native construction units, so MAEs should not be compared across targets.

### Interpretation

1. **Base pan:** strong recovery within this synthetic generator and the current random held-out split. This is a renderer-setting recovery result, not human-perceived placement accuracy.
2. **Width transform:** partial recovery. A substantial error remains; this is not a reliable perceived-width estimator.
3. **Movement extent:** not learned reliably. Test R² is negative and ridge is marginally worse than the constant baseline. Do not promote this target or describe movement as learned.
4. The split partitions share parameter ranges and currently check exact configuration/seed uniqueness only. These metrics are not an out-of-distribution or real-audio generalization result.
5. The experiment did not evaluate human perception, depth, ambience, source separation, or real recordings.

### Next research actions

- Diagnose movement failure with controlled feature ablations and time-resolved pan-trajectory features.
- Add an independent temporal-frequency measurement before making movement-rate a target.
- Add near-duplicate diagnostics and a genuinely held-out parameter-region evaluation before the next confirmatory run.
- Examine width/pan interaction and source-recipe subgroup errors.
- Keep all raw audio transient and never commit or upload WAVs/stems.


## Run 003 — temporal pan features (2026-12-17)

- Workflow: [Spatial Synthetic Learning Run 003](https://github.com/Cryptic-Systems/Psychic/actions/runs/50072329980), completed successfully.
- Commit: `e8e3a1124cb44dccf0d13a0bd821859138960e40`; feature schema `0.2.0`.
- Added equal-power pan-law inversion of windowed ILD and two trajectory summaries: pan-position standard deviation and p90–p10 excursion range. The inversion is an engineering approximation, not a perceptual position estimate; it assumes a single mono source and is vulnerable to width, content, and dynamics confounds.
- Controlled static-vs-moving unit test passed. It verifies that the feature responds to a deliberately moving synthetic source under a matched static control.
- Test-set results (300 train / 100 validation / 100 test; same generator and overlapping parameter ranges as prior sweep):
  - Base pan: R² 0.9271, MAE 0.0788; constant MAE 0.3255.
  - Movement extent: R² 0.3816, MAE 0.0372; constant MAE 0.0586. Validation R² 0.6300, MAE 0.0271.
  - Width transform: R² 0.4329, MAE 0.1650; constant MAE 0.2288.
- Relative to Run 001, movement test R² improved from -0.0748 to 0.3816. This is a within-generator renderer-setting recovery result, not evidence of perceived movement detection or real-audio generalization. Base-pan and width results remain broadly similar.
- No audio, stems, feature corpus, metrics artifact, or model weights were retained in the repository; workflow output contained aggregate metrics only.
- Next gate: add parameter-region holdouts and factor-stratified diagnostics (source recipe, width, content/dynamics), then compare against a deliberately simple temporal baseline. Do not treat the current random split as OOD validation.


## Run 006 — movement-region extrapolation holdout (2026-12-17)

- Workflow: [Spatial Synthetic Learning Run 006](https://github.com/Cryptic-Systems/Psychic/actions/runs/50076915929), completed successfully.
- Commit: `3ef8f53f5e9c770f5fe6b33c237e472b159a7508`.
- Two ephemeral 500-scene corpora (300 train / 100 validation / 100 test) were generated, extracted, fit, and evaluated. WAVs, feature rows, and model weights were not retained.
- Shared-range control reproduced Run 003 movement test performance: R² 0.3816, MAE 0.03724; validation R² 0.6300, MAE 0.02709.
- Movement-region holdout used disjoint ranges: train [0.00, 0.12], validation [0.12, 0.17], test [0.17, 0.22]. Audit reported zero cross-split config-signature overlap and zero render-seed overlap.
- Holdout movement test: ridge R² -31.4806, MAE 0.07624, RMSE 0.08659; train-mean constant R² -77.2498, MAE 0.13354. Validation ridge R² -15.1198, MAE 0.05096. Despite lower MAE than the constant, both R² values are strongly negative because prediction error is large relative to the narrow target variance within each held-out band.
- Base-pan test R² 0.9165, MAE 0.08300; width-transform test R² 0.4054, MAE 0.1651. These remain synthetic renderer-setting results only.
- Interpretation: movement extent recovery does not extrapolate reliably beyond the training range. Do not promote the current movement regressor. The one-factor holdout is intentionally harsh and reveals a generalization limitation, not perceptual performance.
- Follow-up: inspect target distributions and per-feature/target correlations on each split, then add source-recipe and width-confound stratification plus a transparent movement heuristic. Preserve not_observable for unsupported real-world or perceptual claims.


## Run 007 — split diagnostics and movement extrapolation audit (2026-12-17)

- Workflow: [Spatial Synthetic Learning Run 007](https://github.com/Cryptic-Systems/Psychic/actions/runs/50079393569), completed successfully.
- Commit: `122b6dfb36eebde0bbd12f20d038c495d3a87e8d` (diagnostic implementation); documentation follow-up `c88a1923429223ba69ef4130252b605ccd45828a`.
- The run reported target distributions and per-feature Pearson correlations for both validation and test partitions, for both shared-range and movement-region holdout corpora.
- Shared-range results were consistent with Run 003: base-pan test R² 0.9271, movement-extent test R² 0.3816, and width-transform test R² 0.4329. This remains a within-generator random split.
- Movement-region holdout reproduced the severe extrapolation failure from Run 006: movement test R² -31.4806 and MAE 0.07624 (train-mean constant MAE 0.13354); validation R² -15.1198 and MAE 0.05096. The narrow held-out target bands make R² highly sensitive to small absolute errors; the negative scores still show that prediction error is large relative to within-band variance.
- On the movement-region holdout test split, individual feature/target Pearson correlations were weak (largest absolute values approximately 0.24); pan-position standard deviation r=0.239 and p90–p10 excursion r=0.190. Validation correlations differed (r=0.197 and r=0.249 respectively), reinforcing that simple linear associations are not stable enough to justify promotion.
- Base-pan test correlations were dominated by channel balance (r=-0.939), consistent with its strong synthetic recovery signal. Width-transform test correlations were strongest for inter-channel correlation (r=-0.745) and M/S ratio (r=0.585), consistent with partial recovery of this particular synthetic transform.
- Interpretation: diagnostics do not rescue the movement model. The next experiment must quantify performance across nuisance strata (source recipe, synthetic width, movement cycles, and source level) and compare against an explicit signal-level movement heuristic. These strata are audit metadata only and must never enter the predictive feature vector.
- No audio, stems, feature corpus, or weights were retained. No perceptual or real-recording claims are supported.

## Run 008 — nuisance-stratified diagnostics (in progress)

- Branch: `research/spatial-production-stage-b`; based on the isolated spatial research branch, not `main`.
- Adds nuisance-factor strata to extracted feature records as audit metadata only: source recipe, synthetic width band, movement-cycle band, and source-level band.
- Adds per-split, per-target ridge-versus-constant metrics within each stratum. The predictive feature vector remains unchanged; configuration, seeds, and stratum fields are not model inputs.
- Purpose: identify whether apparent movement-setting recovery is concentrated in particular generator recipes or confounded by width, modulation rate, or level. These are exploratory subgroup diagnostics, not perceptual validation or a substitute for independent generator holdouts.
- The run will generate WAVs only in the ephemeral runner, print aggregate metrics, and retain no raw audio, stems, feature corpus, or model weights.


## Run 008 — nuisance-stratified diagnostics (2026-12-17)

- Workflow: [Spatial Synthetic Learning Run 010](https://github.com/Cryptic-Systems/Psychic/actions/runs/50086460619), completed successfully. (The CI validation for the same commit was run 1420; its retry passed all six jobs.)
- Commit under test: ce2591464bc83ab058f81778b818b11b3143a821; experiment version 0.3.1; feature schema unchanged at 0.2.0.
- Two ephemeral 500-scene corpora were evaluated: shared parameter ranges and movement-region holdout. Each used 300 train / 100 validation / 100 test. WAVs and feature rows remained in the runner's temporary directory; only aggregate logs were retained.
- Nuisance strata (source recipe, synthetic width band, movement-cycle band, source-level band) were audit metadata only and were excluded from model inputs. Subgroup metrics were computed separately for validation and test.

### Shared-range movement-setting results

- Overall test: R² 0.3816, MAE 0.03724; train-mean constant MAE 0.05863. Validation R² 0.6300, MAE 0.02709.
- Source recipe was the clearest split: harmonic R² 0.8772 / MAE 0.01919 (n=32); noise R² 0.8629 / MAE 0.01864 (n=31); percussive R² -0.2438 / MAE 0.06842 (n=37), with slightly negative MAE improvement over the constant baseline (-0.00338).
- Synthetic width: narrow R² 0.5837 / MAE 0.03207 (n=39); medium R² 0.4156 / MAE 0.03886 (n=33); wide R² -0.1813 / MAE 0.04251 (n=28). The wide subgroup's MAE improvement over constant was only +0.01310.
- Source level: quiet R² 0.7156 / MAE 0.02700 (n=30); medium R² 0.5244 / MAE 0.03113 (n=36); loud R² -0.0509 / MAE 0.05274 (n=34), with only +0.00718 MAE improvement over constant.
- Movement-cycle bands were more similar: fast R² 0.3934 / MAE 0.04133 (n=63); slow R² 0.3277 / MAE 0.03027 (n=37). These are small exploratory subgroups, not confirmatory estimates.

### Movement-region holdout

- Overall test reproduced the extrapolation failure: R² -31.4806, MAE 0.07624, RMSE 0.08659; train-mean constant MAE 0.13354. Validation R² -15.1198, MAE 0.05096.
- Every reported nuisance subgroup had strongly negative R². Percussive remained the hardest recipe (R² -47.80, MAE 0.10752); harmonic was least poor (R² -15.50, MAE 0.04965). These R² values are especially sensitive to the narrow held-out target variance, but they confirm no reliable extrapolation.

### Interpretation and decision

1. Run 008 explains part of the shared-range movement score: the ridge baseline works substantially better on harmonic/noise textures than on percussive textures, and degrades under wide synthetic width and loud source levels.
2. The movement-cycle subgroup split alone does not explain the failure; fast and slow groups have comparable, modest performance.
3. The disjoint movement-region test remains a decisive failure across all strata. Do not promote the movement regressor, even with its positive MAE improvement over a shifted train-mean constant; its very negative R² shows poor fit relative to the held-out target variance.
4. These are construction-setting results from one procedural generator, not perceived movement detection, psychoacoustic validation, or real-recording generalization. Small subgroup sizes and correlated nuisance factors limit causal interpretation.
5. No model weights, feature corpus, WAVs, or stems were retained.

### Next gate — movement evidence and abstention

- Add a transparent signal-level movement diagnostic that compares windowed pan-trajectory excursion with content-stability evidence; report both separately rather than collapsing them into a perceptual movement label.
- Include adversarial controls: fixed pan with changing percussive content/level, moving pan with stable content, width changes, and silent/low-energy windows.
- Calibrate any decision thresholds on train only, choose operating points on validation, and report held-out test plus movement-region holdout. Include an explicit abstain/insufficient-evidence state.
- Keep movement-vs-content causality as not observable from proxies alone unless the controlled evidence supports only the narrow synthetic diagnostic claim. Do not use nuisance strata as model features.
