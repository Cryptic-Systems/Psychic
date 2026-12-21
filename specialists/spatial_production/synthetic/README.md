# Synthetic generator, source references, DSP probes, and parameter sweeps

A standard-library-only procedural stereo-scene generator. It creates original harmonic, percussive, and noise textures, supports per-source placement/movement/relative levels and explicit frequency offsets, writes stereo PCM16 WAV, and records exact construction parameters in a JSON sidecar. Companion exporters provide dry per-source stereo references for selected benchmark cases.

## Run

```bash
python generator.py --output /tmp/psychic_scene.wav --seed 11 --sources 3 --pan -0.25 --movement 0.4 --width 0.7 --reverb-decay 0.9
python benchmark.py --manifest-only --output-dir /tmp/psychic-spatial-manifest
python benchmark.py --output-dir /tmp/psychic-spatial
python parameter_sweep.py --output-dir /tmp/psychic-spatial-sweep
python parameter_sweep.py --output-dir /tmp/psychic-spatial-sweep-rendered --render
python parameter_sweep.py --output-dir /tmp/psychic-spatial-isolation --movement-region-holdout --movement-isolation
python -m unittest -v
```

The parameter sweep defaults to 300 train, 100 validation, and 100 test scenes. Without `--render`, it writes only a JSONL manifest and split audit; with `--render`, it writes WAVs locally. WAVs, sidecars, and references are runtime artifacts. Keep them outside the repository; do not commit or upload audio.

## Parameter-sweep dataset (v0.1)

`parameter_sweep.py` creates deterministic, independently sampled **single-source** scenes for recovering three supervised renderer settings: base pan, movement extent, and the synthetic stereo-width transform. Movement cycles vary as a nuisance setting, not a target, because the current scalar summary features do not yet establish reliable movement-rate recovery. It records the complete generator configuration, explicit target units/semantics, a configuration signature, deterministic scene ID, and split assignment.

The audit checks unique render seeds and exact configuration signatures across partitions. This is an initial reproducibility and exact-duplicate check, **not yet a strong near-duplicate or out-of-distribution split guarantee**. Train/validation/test draws share the same parameter ranges unless `--movement-region-holdout` is selected. Do not interpret held-out scores as broad generalization. The generated targets are construction settings, not perceived placement, movement, or width.

### Controlled movement isolation

Use `--movement-region-holdout --movement-isolation` together to test movement extent while keeping all other scene variables fixed: one harmonic source realization (fixed source seed), 2.0 seconds, centered start pan, one movement cycle, zero stereo-width transform, dry signal, and -6 dB source level. Unique scene IDs/seeds remain separate from the fixed source seed, so the underlying generated waveform is held constant and only the movement trajectory changes. The train, validation, and test ranges remain [0.0, 0.12], [0.12, 0.17], and [0.17, 0.22], respectively. Render seeds remain unique, and configuration signatures are audited across splits.

This is a controlled **synthetic renderer-setting** ablation. It can help distinguish movement-feature failure from nuisance-variable interference in this generator; it cannot establish human movement perception, real-world generalization, or calibrated perceptual accuracy. The normal mixed-nuisance sweep remains unchanged and should be compared with this isolation condition.

The metadata-only mode is safe to run in CI. Rendered WAVs must remain local/transient. No training dataset is checked into Git or Hugging Face.

## Controls

- `placement_pan`: shared base pan, -1 (left) to +1 (right).
- `source_pan_offsets`: optional independent per-source offsets; length must equal source count.
- `movement_extent`: shared sinusoidal pan excursion.
- `source_movement_extents`: optional independent per-source movement amounts.
- `source_kinds`: optional per-source `harmonic`, `percussive`, or `noise` recipe.
- `source_level_offsets_db`: optional per-source gain offsets relative to `source_level_db`, in dB and bounded to [-60, 24]. These preserve relative source balance while the final scene limiter applies one shared peak scale.
- `source_frequency_offsets_hz`: optional per-source offsets from the seeded base frequency.
- `stereo_width`: amount of delayed polarity-opposed side component.
- `reverb_decay_s`: deterministic feedback-delay ambience field; zero is dry.
- `direct_to_reverb_db`: direct-to-generated-wet balance when reverb is enabled.
- `source_count` and `source_spacing_hz`: known mixture construction and spectral spacing.

These parameters are construction truth, not perceptual labels. The generator is a controlled test-signal instrument, not a realistic room or production simulator. Source count does not prove perceptual separability; recipe families are synthetic abstractions, not instrument recordings.

## Source references

`source_references.py` exports one stereo reference per source for selected benchmark cases. References preserve configured source pan/movement/relative level and use one shared final peak scale, but are pre-width and pre-reverb; they sum to the dry spatialized mixture within PCM quantization, not the final effected mix. The reference renderer uses the same `source_seed` as the scene renderer so paired source references reconstruct the intended mix even when an explicit source seed is supplied. Keep references outside the repository.

## Frequency-dependent panning

The generator supports a controlled one-pole two-band pan transform per source. Separate low-band and high-band pan offsets are applied around a configurable crossover (700 Hz by default). This allows counterfactual scenes where similar source spectra occupy opposite low/high spatial positions, compared with co-located controls. It is a deliberately simple synthetic effect, not a claim about production practice or human localization.

## Pairwise and temporal diagnostics

- `source_diagnostics.py` compares source pairs using coarse log-frequency Goertzel-profile cosine similarity and distance between mean windowed inter-channel level differences (ILD).
- `temporal_diagnostics.py` computes aligned 250 ms windows at a 125 ms hop by default, reporting per-window spectral-profile similarity and broadband ILD distance, with valid-window counts and summary statistics. Window and hop are configurable.

These are construction-level engineering proxies. They are not psychoacoustic masking estimates, source-separation scores, or human perceptual judgments. Silent/insufficient windows abstain. Temporal similarity does not establish simultaneous masking or audibility; changing source content can alter both spectral and spatial signatures independently of panning.

The temporal probe also reports per-source windowed ILD trajectories, adjacent-window spectral similarity, and RMS as separate spatial/content-change indicators. Paired benchmark cases hold pan fixed while source recipes vary, and vary pan while harmonic recipes remain stable. This supports confound testing but does not identify causality or justify a perceptual movement label.

### Low-energy window handling

The DSP measurement stage marks ILD windows invalid when combined stereo RMS falls below 3% of the peak window RMS in that scene. Feature extraction excludes those windows before computing pan-trajectory summaries and requires at least three valid windows. This reduces tail/noise-floor domination in the broadband ILD proxy; it does not solve source-content confounding or create perceptual movement labels. The pan-measurement schema at that stage was versioned `0.4.0` because this changes measurement semantics. It also records pan-path total variation, directional consistency, direction reversals, and bounded autocorrelation evidence (maximum lag 256 windows). These remain broadband single-source proxies, not calibrated movement or perceptual labels.

### Source-content descriptors (feature schema 0.6.0)

`content_characterization.py` adds six bounded audio-only descriptors: zero-crossing rate, crest factor, RMS-envelope coefficient of variation, log-compressed transient ratio, spectral flatness, and spectral centroid. Spectral summaries use fixed 256-sample frames, a 256-sample hop, and 12 fixed Goertzel probes. They are coarse texture/transience proxies, not source identity, instrument recognition, or perceptual labels. The extractor reads only the WAV samples; it does not use generator configuration or nuisance strata. The schema bump to `0.6.0` is intentional: prior reports with schema `0.5.0` and earlier remain historical and must not be mixed with new feature matrices without explicit schema handling. The transient ratio uses a one-PCM16-LSB denominator floor and `log1p` compression so near-silent percussive tails cannot create unbounded feature magnitudes. These descriptors are being introduced first for measurement diagnostics; their addition does not itself validate movement estimation or authorize a new model.

### Holdout confound reporting

Tiered reports include per-split feature/target correlations and target ranges, plus gold-only error metrics grouped by source recipe, stereo-width band, movement-cycle band, and source level. These are diagnostic summaries only: nuisance strata are not model inputs, and validation/test labels remain excluded from fitting. They help reveal where synthetic-setting recovery breaks down without changing the held-out split.

## DSP measurements

`dsp_measurements.py` reports M/S side-to-mid energy ratio (width proxy), inter-channel correlation and channel balance, and windowed ILD trajectory (placement/movement proxy). It explicitly marks depth, ambience, and source separation as not observable from this limited measurement set.

### Measurement-quality audit (descriptive, not confidence)

`measurement_quality.py` audits support for the windowed ILD trajectory separately from the estimator feature vector. It reports valid-window count/fraction, longest invalid run, supported trajectory span, and the p05/p95 valid-window RMS range. Aggregate summaries are grouped by split and by source-kind, stereo-width, and source-level strata for diagnosis only.

No quality cutoffs or confidence classes are calibrated. The report explicitly marks its classification as `not_calibrated`; these values are not model inputs, perceptual confidence scores, or automatic evidence that a movement estimate is trustworthy. The dedicated `Spatial Measurement Quality Audit` workflow renders audio locally and uploads only the aggregate JSON report.

## Design constraints

- Pure Python standard library; no runtime dependency added to Psychic.
- Deterministic seed handling and versioned manifests.
- Audio is written only to caller-selected runtime paths.
- No audio assets, commercial recordings, or third-party samples are bundled.
- Seed holdout and coarse procedural-family holdout are separate axes. The dedicated recipe split uses harmonic/train, percussive/validation, and noise/test cases; mixed-family cases are excluded. This narrow synthetic-family test is not evidence of real-world generalization.

## Gold/Silver training pipeline (synthetic phase)

The Spatial pipeline reuses the established Bass Gold/Silver *workflow mechanics* rather than cloning its data/training system:

1. Render controlled WAV scenes with `generator.py` / `parameter_sweep.py` into a local temporary directory.
2. Extract the versioned audio-only feature schema with `feature_extraction.py`.
3. Run `tiered_training.py` to build a tiered experiment and fit a confidence-weighted ridge baseline.
4. Evaluate validation and test partitions using construction-truth Gold only; Silver never enters evaluation.
5. Keep scene WAVs, sidecars, feature JSONL, and model outputs local and disposable. Commit code and aggregate reports only.

Example from the repository root:

```bash
python specialists/spatial_production/synthetic/parameter_sweep.py --help
python specialists/spatial_production/synthetic/feature_extraction.py --help
python specialists/spatial_production/synthetic/tiered_training.py --help
```

Tier semantics are intentionally explicit:

- `gold` / `synthetic_construction`: exact generator construction parameters. This is machine-known truth for the renderer, **not human-reviewed Gold** and not a perceptual label.
- `silver` / `dsp_proxy`: bounded signal-derived proxy suggestions, confidence-weighted at 0.20 of Gold. They are training-only and are never used in validation or test.
- Future `human_gold`: reserved for independently reviewed human judgements under the rights-cleared annotation contract. It is not currently present.

This first tiered baseline predicts only the three existing renderer-setting targets (base pan, movement extent, synthetic width transform). It does not claim to learn depth, ambience, perceptual source separation, or human-perceived spatial placement. Those dimensions remain unscored/abstaining until independent measurements and human labels justify them.

### Movement-only calibration ablation

The controlled movement-isolation workflow also runs `movement_calibration.py`. It fits a small predeclared set of one-feature affine calibrations using training rows only, selects the candidate with lowest validation MAE, then evaluates that selected candidate once on the untouched higher-movement test partition. The existing confidence-weighted tiered ridge is reported as a comparator on the same partitions.

This tests whether a compact monotonic proxy-to-setting calibration extrapolates better than the multivariate ridge model when nuisance variables are fixed. Candidate features and selection policy are fixed in code; test labels are not used for fitting or selection. The result remains synthetic renderer-setting recovery only. It does not establish a human movement-perception model or justify deployment.

### Frozen calibration transfer check

After the controlled isolation calibration is selected, `movement_transfer_evaluation.py` loads its frozen feature and affine parameters and evaluates them unchanged on the separate mixed-condition movement-region holdout feature set. It reports each external split separately and performs no fitting, feature selection, or threshold tuning on that dataset. This is the next check for whether the near-perfect isolated relationship survives source, level, width, and other nuisance variation. A poor transfer score is evidence that the proxy is condition-dependent, not a reason to tune against the external test. Results remain synthetic construction truth, not perceptual validation.

### Mixed-condition movement calibration

The workflow runs a second, independent calibration on the mixed-condition movement-region dataset. It fits candidate one-feature affine proxies on that dataset's training partition, selects only by its validation partition, and evaluates once on its untouched higher-movement test partition. This is distinct from the frozen-transfer check: frozen transfer measures portability of the isolation calibration, while mixed-condition recalibration measures whether the current feature candidates can learn a condition-aware mapping from mixed-condition training evidence. Both are synthetic renderer-setting experiments; neither establishes human perceptual accuracy. The report records its dataset condition explicitly.

### One-factor movement nuisance ablations

The movement-region holdout has three additional controlled datasets. Each fixes the source waveform seed, duration, source count, source level, movement-cycle rate, reverb, and all but one scene property; the named property alone varies:

- `placement_pan`: starting pan varies while stereo width remains zero.
- `stereo_width`: stereo-width transform varies while starting pan remains centered.
- `source_kind`: harmonic, percussive, and noise source recipes vary with all other settings fixed.

Each dataset retains the same movement-region split (train 0.0–0.12, validation 0.12–0.17, test 0.17–0.22), fits only on training construction truth, selects the univariate calibration on validation, and evaluates once on untouched test. A matched tiered-ridge report is retained as a comparator. These are diagnostic renderer-setting experiments, not perceptual labels or evidence of real-recording generalization. Audio remains ephemeral in the CI runner; only split audits and metadata metrics are uploaded.

### Condition-aware movement experiment

The mixed-condition movement-region holdout includes a predeclared interaction model. It uses only audio-derived pan-trajectory, inter-channel, and mid/side measurements. It expands pan-trajectory proxies with interactions against measured acoustic-context proxies, fits on training construction truth only, selects ridge strength on validation MAE, and evaluates the untouched higher-movement test split once. A matched global audio-feature ridge baseline is evaluated on the same partitions.

Generator configuration and nuisance strata (including source recipe and width bands) are explicitly excluded from model inputs; strata are retained only for post-hoc subgroup reporting. The experiment is a bounded test of whether observable acoustic context can condition the movement calibration. It is not human-perception validation. If it does not materially improve held-out error and subgroup consistency, do not keep expanding this interaction model; improve the measurements and acquire independently reviewed Gold data instead.

### Full-range movement coverage experiment

The ordinary mixed-nuisance sweep samples movement extent across [0.0, 0.22] independently in train, validation, and test. Each split uses its own deterministic seed, with unique render seeds and configuration signatures audited across all 500 scenes (300/100/100). This is the in-range generalization experiment: validation and test cover the same movement domain as training but contain different scene configurations. It must be distinguished from `--movement-region-holdout`, which deliberately withholds [0.17, 0.22] from training and measures extrapolation.

The workflow evaluates both the confidence-weighted tiered ridge baseline and the predeclared one-feature affine movement calibration on this full-range dataset. The affine candidate is fitted on training rows, selected by validation MAE, and evaluated once on the untouched test partition. Neither model receives generator settings or nuisance labels as inputs. These scores measure synthetic renderer-setting recovery only, not human movement perception or real-recording generalization.

### Independent full-range replications

The full-range movement benchmark can be repeated with `--seed-offset`, which offsets all three deterministic split seeds while preserving the same sampling policy and target range. This creates a genuinely separate set of scene configurations rather than rerunning the same manifest. The research workflow runs two additional 300/100/100 replications (offsets 100000 and 200000) and compares the tiered ridge with the train/validation-selected affine calibration on each untouched test set. Aggregate reports only are retained; per-scene manifests, sidecars, feature matrices, and WAVs remain ephemeral in the runner.


### Paired envelope counterfactual (measurement stress test)

`envelope_counterfactual.py` renders 24 scenes for each of the harmonic, noise, and percussive source recipes, then applies three gain profiles to each exact same stereo render:

- `flat`: constant gain.
- `front_decay`: exponential decay across the scene.
- `late_ramp`: gain rises to unity over the first 35% of the scene.

The gain is shared sample-by-sample across left and right channels. Within each matched scene, source waveform, source recipe, movement construction, pan path, and stereo image are held fixed. Only temporal amplitude support changes. The script reports aggregate valid-window/span statistics and changes in audio-derived pan trajectory features relative to the flat version. It does not fit a model or retain per-scene results. This is a synthetic measurement stress test, not perceptual evidence or calibrated confidence.

The first run (Spatial Envelope Counterfactual workflow run 2, commit `0d9673e12ee8b1ff2b519cd008bd1e73225a148f`) found that front-decay reduced median valid coverage to 0.65 for harmonic and noise scenes, and to 0.30 for percussive scenes (whose flat baseline was already 0.45). Median absolute pan-position standard-deviation changes versus flat were 0.01149, 0.00979, and 0.00218 respectively. Thus temporal support can change the measured movement proxy even when the spatial trajectory is identical. These results motivate condition-aware support diagnostics and abstention research, not new thresholds or estimator inputs.


### Frozen estimator envelope stress test

`paired_envelope_estimator_audit.py` fits the existing confidence-weighted ridge movement estimator on flat-profile training scenes only, then evaluates the exact same unseen test renders under flat, front-decay, and late-ramp gain profiles. Validation is flat-only and kept separate. Silver proxies are generated from flat training features and remain low-weight training-only evidence. Test variants are paired by base scene; unsupported trajectories are counted as abstentions, not assigned zero error. Reports retain only aggregate metrics.

The workflow now runs two independent seeds with 60 scenes per source kind per seed (harmonic, noise, percussive). It reports profile metrics, paired absolute-error changes versus flat, and source-kind breakdowns. This is a synthetic estimator stress test, not perceptual validation, calibrated confidence, or real-recording generalization. The unchanged reference estimator is not modified by the audit.


### Graded envelope dose response

The paired envelope suite includes four exponential decay doses, with shared-channel gain profiles exp(-a·t) for a = 1.5, 3, 6, and 9, plus flat and late-ramp controls. The frozen estimator is trained only on flat scenes and tested on paired variants of unseen base scenes. Support/error associations are post-fit report-only diagnostics, pooled and within source family. The workflow uses two independent seeds and 60 scenes per source kind per seed. No source labels or renderer settings enter the estimator or support diagnostics.


### Relative source-level controls (generator v0.5.0)

The scene renderer now supports optional `source_level_offsets_db`, one gain offset per source, bounded to [-60, 24] dB. Each source is scaled before summation; the scene still receives one shared peak-normalization scale, so the relative balance is retained. The source-reference exporter applies the same per-source gains and shared scale, and now honors an explicit `source_seed` exactly as the scene renderer does. These controls make it possible to stress-test mixtures where one source is dominant or nearly masked by another. They are construction parameters only, not perceptual masking or audibility labels.
