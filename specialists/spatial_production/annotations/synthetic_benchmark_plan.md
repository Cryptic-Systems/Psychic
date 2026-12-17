# Synthetic Spatial-Audio Benchmark Plan

**Status:** Approved direction for initial development; implementation pending.

## Purpose

Build a reproducible, reviewer-free benchmark from original audio generated specifically for this project. Use it to validate signal-processing measurements and controlled spatial transformations before making perceptual claims.

The benchmark is not a substitute for human listening validation. It establishes ground truth about generation parameters and transformations, not universal human judgments about how a mix sounds.

## Data and rights boundary

- Generate all benchmark source signals and mixtures in-house from original synthesis, procedural sound generation, or code-created test signals.
- Do not sample, stem-separate, imitate, or incorporate commercial recordings or copyrighted compositions.
- Keep generated audio local and transient during development. Do not commit audio files or upload raw audio to GitHub or Hugging Face.
- Version generator code, parameter specifications, deterministic seeds, metadata schemas, and aggregate test results.
- If third-party libraries or sound generators are used, review their licences and the licences of any bundled assets before use.
- A future real-audio robustness set must be independently rights-cleared per recording, with evidence and attribution recorded. Public availability alone is not permission.

## Six independent dimensions

1. **Stereo width:** controlled inter-channel differences, from identical mono channels through narrow and broad stereo configurations.
2. **Depth:** controlled direct/reverberant balance, level, spectral attenuation, and early-reflection cues. Treat these as simulated cues, not literal physical distance.
3. **Placement:** known static left/centre/right and intermediate positions, with explicit mono and non-observable cases.
4. **Movement:** known time-varying pan trajectories, including stable controls and smooth or abrupt motion.
5. **Ambience:** controlled dry signals and generated room/reverb/early-reflection responses with documented decay parameters.
6. **Source separation:** mixtures with known source stems and controlled overlap, masking, level balance, and spatial differentiation.

Dimensions must be varied independently where possible and in selected combinations. Include confounds and counterexamples: wide but crowded mixtures, dry but well-separated sources, reverberant but narrow mixes, and stationary but clearly positioned sources.

## Benchmark construction

- Use deterministic seeds and store generator version plus all generation parameters.
- Generate multiple original source types (e.g. tones, noise, synthesized percussion, procedural harmonic textures, and simple speech-like synthetic signals where licensing is unambiguous).
- Avoid relying on a single waveform or source family.
- Create paired/control examples where one target dimension changes while other parameters remain fixed.
- Include factorial and interaction cases so a model cannot solve one dimension by exploiting another.
- Include negative controls, boundary cases, and deliberately ambiguous cases.
- Keep source stems and generation metadata separate from the evaluation input.
- Split by generator seed, source recipe, and parameter family so near-duplicate renders cannot leak across train/validation/test.

## Ground truth and interpretation

Ground truth records the known construction parameters and derived objective properties. It does not assert that a human listener would assign a particular perceptual ordinal score.

Use two layers:
- **Construction truth:** exact generation settings and measurable signal properties.
- **Perceptual hypotheses:** optional ordinal descriptions used only as provisional hypotheses, explicitly marked unvalidated until human review.

Do not silently convert DSP thresholds into perceptual labels. Keep numerical measurements, categorical hypotheses, and human judgements distinct.

## Initial measurements to investigate

| Dimension | Candidate measurements | Important caveat |
|---|---|---|
| Width | Mid/side energy, inter-channel correlation, channel similarity | Width metrics depend on content and level; no single metric equals perceived width. |
| Depth | Direct/reverberant ratio, early/late energy, level and spectral cues | Simulated depth cues do not establish perceived distance in arbitrary mixes. |
| Placement | Inter-channel level and time differences, frequency-dependent pan estimates | Mono, decorrelated, or complex sources may make position ambiguous. |
| Movement | Time-varying pan/ILD/ITD and stereo-energy trajectories | Movement must be distinguished from changing source content. |
| Ambience | Decay estimates, early-reflection energy, late reverberant energy | Effects and source envelopes can confound estimates. |
| Separation | Known stem contribution, overlap/masking measures, source-wise spatial/spectral distinctness | Mixture metrics are proxies; separation is not the same as successful source separation. |

These are research candidates, not approved features or validated perceptual predictors.

## Evaluation

- Evaluate each dimension independently.
- Report objective measurement error against known construction parameters where a meaningful target exists.
- Report classification performance only for explicitly defined synthetic construction categories.
- Include calibration, confidence, and abstention/not-observable behavior.
- Test cross-recipe and cross-seed generalization, not just random excerpt splits.
- Report failure cases and parameter ranges where measurements are undefined or unreliable.
- Do not present synthetic benchmark performance as evidence of real-world perceptual accuracy.

## Human review later

When the benchmark and baseline are stable, the project owner may review a curated set of examples. This is a later perceptual-validation stage, not a prerequisite for generating synthetic data or building the first DSP baseline. Owner review should be recorded separately from synthetic construction truth; it must not overwrite it.

## Exit criteria for this phase

- Reproducible generator specification and deterministic seed handling.
- Rights-reviewed dependencies and no unlicensed bundled assets.
- Independent dimension controls and interaction/counterexample coverage.
- Leakage-resistant train/validation/test partitioning by recipe and seed.
- Documented distinction between construction truth, DSP measurements, provisional hypotheses, and human judgements.
- No raw audio committed or uploaded.
