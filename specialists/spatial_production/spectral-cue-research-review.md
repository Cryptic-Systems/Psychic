# Spatial spectral-cue research review and next experiment

## Purpose and scope

This note records an external literature review prompted by the failure of broadband ILD movement proxies and the instability of the synthetic source-count challenger. It is a research plan, not evidence that Psychic currently performs binaural localization, source separation, or perceptual source counting.

The current renderer produces stereo equal-power panning, optional synthetic width, a simplified two-band frequency-dependent pan effect, and a deterministic feedback-delay reverb. It is not a head-related transfer-function (HRTF) renderer, measured room simulator, microphone-array simulator, or calibrated binaural capture chain. Therefore, binaural psychoacoustic results below inform hypotheses and feature design, but cannot be treated as directly transferable performance claims for Psychic's present stereo generator.

## External research findings

### 1. Spatial cues are time-frequency observations, not one broadband pan value

Mandel and Ellis (2007), *EM Localization and Separation Using Interaural Level and Phase Cues*, model interaural level difference (ILD) and interaural phase difference (IPD) over the interaural spectrogram. Their EM approach assigns time-frequency observations probabilistically to candidate sources and estimates source-specific frequency-dependent cues. The paper's important modeling assumption is that a time-frequency point is dominated by one source. It is not a guarantee: overlapping sources, reverberation, and correlated components can violate that assumption.

Source: https://www.ee.columbia.edu/~mim/work/waspaa07.pdf

Mandel and Ellis (2009), *Model-Based EM Source Separation and Localization*, likewise model frequency-dependent ILD/IPD and explicitly note phase wrapping/spatial aliasing issues. This reinforces that frequency-specific spatial evidence must be treated jointly with frequency and time, rather than averaged into one scalar.

Source: https://www.ee.columbia.edu/~dpwe/pubs/MandWE09-messl.pdf

### 2. ILD alone is not enough; IPD/ITD and coherence carry distinct information

The review *The cocktail-party problem revisited: early processing and selection of multi-talker speech* describes ITD, ILD, and interaural decorrelation/coherence as distinct binaural cues. Reverberation changes interaural coherence because reflections arrive differently at the two ears. The cues also depend on source directivity, room geometry, and listener/head geometry.

Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC4469089/

A 2018 psychoacoustic study of across-channel ILD processing found that unresolved and resolved frequency-band interferers affect ILD discrimination differently, with effects depending on frequency region and interaural decorrelation. It cautions against assuming that a fixed cross-band ILD spread has a universal interpretation.

Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC5798994/

### 3. Mixture separation benefits from source structure and spatial structure together

Mandel and Ellis (2011), *Combining Localization Cues and Source Model Constraints for Binaural Source Separation*, combine binaural ILD/IPD evidence with a prior over source spectral statistics. Their approach is more than thresholding frequency-band disagreement: it jointly models which time-frequency observations plausibly belong to each source and the expected spectral structure of those sources.

Source: https://www.sciencedirect.com/science/article/pii/S0167639311000045

The 2021 paper *Clustering of Spatial Cues by Semantic Segmentation for Anechoic Binaural Source Separation* uses separate learned segmentation models on ILD and IPD spectrograms. It is an example of time-frequency structure learning, but its anechoic binaural setting and speech task are not directly equivalent to Psychic's procedural stereo music/environmental scenes.

Source: https://www.sciencedirect.com/science/article/pii/S0003682X20306708

### 4. Reverberation and reflections can imitate or distort spatial evidence

Research on binaural source separation that models comb-filter effects and interaural coherence emphasizes that early reflections interact with direct sound and can change phase/coherence patterns. A simple direct-sound-only spatial cue model can therefore be brittle in reverberant conditions.

Source: https://personalpages.surrey.ac.uk/w.wang/papers/RemaggiJW_TALSP_2019.pdf

## What this means for Psychic

1. The existing broadband ILD proxy is not a source-specific movement measurement in mixtures. This has already been demonstrated by Psychic's own separated-stationary synthetic counterexample.
2. Cross-band ILD spread is not a sufficient mixture detector. Psychic's single-source frequency-dependent panning counterexample demonstrates the same ambiguity from the other direction.
3. The next useful unit of evidence is a time-frequency cell or short time-frequency patch, not a scene-level average. Candidate measurements should include bandwise ILD, interchannel phase difference, and interchannel coherence, plus how those measurements evolve over adjacent frames.
4. Any source grouping model must test the single-dominant-source-per-time-frequency assumption. Where multiple sources overlap in a band, evidence should become less decisive, not more confident.
5. Source spectra and spatial cues should be analyzed jointly, but source-family identity must not become a shortcut. Hold out source recipes and spectral-overlap patterns.
6. Current renderer limitations matter: its stereo pan does not provide physically grounded ITD/HRTF cues. Implementing an IPD feature on this renderer may measure phase consequences of the synthetic channel mix, not realistic head-related localization. A future HRTF/room renderer would require a separate design and validation decision.

## Proposed next experiment: matched time-frequency counterfactuals

### Question

Can audio-only time-frequency spatial consistency distinguish:
- a single source with frequency-dependent panning;
- multiple stationary sources at different pans;
- a moving single source;
- stationary multi-source mixtures whose relative energy changes over time;
without learning source recipe, absolute loudness, or renderer metadata?

### Paired scene families

Render matched, deterministic pairs from the current generator:

A. Single-source, frequency-dependent pan: one source with distinct low/high pan offsets and randomized crossover.

B. Two-source, stationary, spectrally separated: two stationary sources at distinct pans with non-overlapping or weakly overlapping dominant spectral regions.

C. Two-source, stationary, spectrally overlapping: two sources with deliberately overlapping fundamentals/harmonics or broadband noise; sweep relative level.

D. Two-source, stationary, same-pan control: two sources co-located to test whether source count alone can be inferred when spatial cues do not separate them.

E. Single-source, moving control: one source with time-varying pan but no frequency-dependent pan.

F. Two-source, one-moving/one-static: retain a vector of construction truths; do not invent a scalar mixture movement target.

Use identical primary source seed and matched primary-source settings across each counterfactual family. Match peak/RMS loudness after rendering for a dedicated nuisance-control split, but preserve an additional unnormalized split so loudness normalization itself cannot hide a failure. Randomize source recipes and do not use construction labels as features.

### Candidate audio-only measurements

For each short-time Fourier or equivalent analysis cell:
- per-band ILD (log left/right energy ratio);
- interchannel phase difference, with phase wrapping handled explicitly;
- interchannel magnitude-squared coherence or normalized cross-spectrum magnitude;
- per-band energy and local SNR/support;
- adjacent-frame continuity of ILD/IPD/coherence;
- cross-band agreement conditioned on whether bands are actually energetic;
- robust dispersion/entropy of spatial-cue clusters, not just the global band mean/range.

A time-frequency analysis must define its window, hop, band edges, numerical floors, and behavior for silent/low-energy bins. Report valid-bin coverage. Do not interpret undefined/low-support bins as zero spatial evidence.

### Evaluation design

- Train only on designated training scene families; freeze feature definitions and all thresholds before test evaluation.
- Hold out source recipe combinations, spectral-overlap levels, crossover frequencies, pan separations, and relative source-level combinations.
- Include independent procedural seed offsets.
- Include adversarially matched pairs whose broadband ILD, cross-band ILD spread, and overall loudness are similar while construction differs.
- Report ROC AUC and balanced accuracy, but always include false-alarm and mixture-miss rates at a validation-selected threshold, plus calibration/score distributions and subgroup results.
- Evaluate selective risk by condition. A score margin is not a probability and is not a safe abstention signal unless risk/coverage transfers across conditions.
- Keep scene-level source-count classification separate from source-specific movement estimation. A one-moving/one-static mixture has no valid scalar movement target.
- Save only aggregate metadata reports; WAVs and detailed per-scene features remain ephemeral.

### Predeclared failure criteria

Reject operational use if any of the following occurs:
- either independent seed has a held-out condition with balanced accuracy below 0.75;
- false-alarm or mixture-miss rate exceeds 0.20 in any predeclared critical subgroup;
- threshold behavior reverses materially across seeds;
- performance depends on source recipe, overall level, or one renderer setting;
- selective risk fails to improve consistently as coverage is reduced;
- matched counterfactuals with similar measured cues remain systematically confused.

These are research screening gates, not safety certification or perceptual validation. Passing them would only justify a larger independent synthetic study.

## Decision

Do not add another source-count classifier or expand the current ridge model yet. First implement and test a small, deterministic time-frequency measurement audit with no fitted model. Establish which measurements change under each controlled counterfactual and identify non-identifiable pairs. Only then decide whether a source-grouping challenger is justified.

Do not add IPD/coherence features to the production feature schema until the generator's phase/spatial semantics are explicit, tests cover phase wrapping and low-energy behavior, and a physically meaningful stereo/binaural validation path is agreed. No automatic mixture classification, source separation, movement gating, confidence threshold, or abstention policy is authorized by this research note.

## Current evidence boundary

- Synthetic construction only; no human-reviewed Gold labels.
- No real-recording validation.
- Current stereo generator is not HRTF/binaural ground truth.
- DSP and time-frequency measurements are engineering diagnostics, not perceptual labels.
- The research direction is to improve evidence and abstention, not to make the system more confident from ambiguous cues.


## Implemented measurement probe (research-only)

The first bounded probe is implemented in
`specialists/spatial_production/synthetic/time_frequency_spatial_cues.py`,
with tests in `test_time_frequency_spatial_cues.py`.

- Standard-library-only, deterministic Hann-windowed direct-DFT probes at six fixed frequencies (250, 500, 1000, 2000, 4000, 6000 Hz).
- 512-sample frames and 256-sample hop by default; frame size is bounded to powers of two from 128 to 4096.
- Per-frame/per-frequency ILD in dB and IPD in circular radians.
- Per-frequency inter-frame cross-spectral coherence, calculated as the magnitude of the sum of complex cross spectra divided by the square root of accumulated channel energies.
- Frames below a PCM16-LSB RMS support floor are marked invalid; invalid frames have no cue rows. Silence therefore remains unsupported, not zero-valued evidence.
- The report preserves per-frame cue observations and valid-frame coverage; it does not emit source-count predictions, confidence, or source identities.
- Tests cover identical channels (zero ILD/IPD and near-unit coherence), phase wrapping range, silence/unsupported behavior, and invalid analysis geometry/Nyquist probes.

Important limitations:
- Fixed-frequency probes are a compact diagnostic, not a full-resolution STFT or perceptual filterbank.
- The coherence measure aggregates over time and can be dominated by high-energy frames; it is not a calibrated binaural coherence estimator.
- The support gate is a numerical guard only, not a calibrated reliability threshold.
- The current stereo renderer does not provide HRTF-grounded IPD/ITD semantics.
- No mixture-classification experiment or model fitting has yet been run with these measurements.

The probe is registered in the Spatial synthetic test suite and the multi-source ambiguity workflow. CI and the workflow are pending at the time of this note. No production feature schema or model has changed.


## Matched time-frequency counterfactual audit — measured outcome

The first implemented audit ran successfully on two independent 12-seed sets (72 scenes per set; 144 total) at branch commit `564bb460562793c4f4c1b441b1cf05ba6196c732`. The workflow retained only aggregate JSON; WAVs and per-scene feature rows were ephemeral. No model was fitted and no threshold was selected.

| Construction condition | Median cross-band ILD spread (dB), seed set A / B | Median band temporal ILD range (dB), A / B | Median inter-frame coherence, A / B |
|---|---:|---:|---:|
| Single source, frequency-dependent pan | 11.01 / 10.91 | 2.76 / 2.30 | 0.9999 / 1.0000 |
| Two stationary, spectrally separated | 9.05 / 9.13 | 45.24 / 44.02 | 0.664 / 0.679 |
| Two stationary, spectrally overlapping | 7.27 / 7.35 | 46.15 / 45.82 | 0.659 / 0.664 |
| Two stationary, same pan | 0.00 / 0.00 | 0.00 / 0.00 | 1.000 / 1.000 |
| Single moving source | 0.22 / 0.25 | 17.45 / 17.39 | 0.804 / 0.803 |
| One moving + one static source | 6.73 / 11.92 | 19.97 / 19.48 | 0.996 / 0.996 |

All conditions had 100% valid-frame coverage under the numerical support floor. This is a renderer/test coverage observation, not a claim that all cue bins are perceptually reliable.

### Interpretation and decision

**Audit-design correction:** the source kinds in this experiment were broadband noise. The renderer's `source_frequency_offsets_hz` changes the fundamental frequency used by harmonic sources, but the noise source generator does not use that parameter. Therefore the former “separated” and “overlapping” labels were invalid; those recipes were not spectral-separation counterfactuals, and the third recipe duplicated the opposed-envelope condition. The results above should be interpreted only as pan-separated stationary broadband-noise dominance controls. The follow-on stress audit removes those labels and adds independently varied envelope depth/rate/phase, relative source level, and a moving-plus-static mixture.

1. **Cross-band ILD spread does not identify source count or movement.** The single frequency-panned source produces more spread than the separated stationary mixture in both seed sets. The one-moving/one-static mixture also shifts substantially between seed sets (6.73 vs 11.92 dB).
2. **Temporal ILD range is confounded by stationary mixtures.** The stationary two-source conditions produce much larger temporal ranges (~44–46 dB) than the single moving source (~17.4 dB). In this renderer, changing source dominance/interference can create large time-varying band ILD even when both sources are stationary. It must not be read as source motion.
3. **Inter-frame coherence is not a simple movement or source-count score.** The one-moving/one-static mixture is near 0.996, while the single moving source is ~0.803; stationary spectral mixtures are ~0.66. This ordering is not a stable monotonic measure of either property.
4. **The same-pan two-source control is a useful non-identifiability case.** Its aggregate spatial cues collapse to zero spread and zero temporal range, with coherence 1.0. These measurements cannot reveal the hidden source count when the rendered channels carry no separating spatial evidence.
5. The two seed sets broadly reproduce several condition-level patterns, but the one-moving/one-static cross-band spread shows material seed sensitivity. These are descriptive medians, not inferential statistics or classifier performance.

**Decision:** reject these three scene-aggregate summaries as standalone movement, source-count, or mixture-confidence signals. Do not add them to the production feature schema and do not train a classifier from these aggregates. Keep the low-level ILD/IPD/coherence probe research-only.

### Next experiment

The next useful step is not another classifier. Build a more controlled *within-band temporal* counterfactual that separates source motion from source-dominance modulation:
- add stationary-source controls with deliberately varied relative gain/envelope and phase relationships, while holding pans fixed;
- include matched moving-source scenes with the same source waveform/envelope and level trajectories;
- inspect per-frame/per-frequency cue trajectories and support, not only scene medians;
- report distributions and matched-pair differences across independent seeds, with no threshold fitting;
- test whether the current coherence aggregation is dominated by a few high-energy frames, and compare frame-local normalized cross-spectrum measures with explicit support;
- preserve a no-evidence/ambiguous outcome for same-pan or overlapping mixtures.

Only if a cue survives these counterfactuals and independent held-out conditions should a narrowly scoped challenger be considered. Any future source grouping or movement estimate remains separate from human-perceptual validation.

The broad CI run for this commit passed Linux, Windows, Android NDK, Flutter FFI, and model-dataset-contract jobs; macOS was skipped by the workflow. The dedicated matched-audit workflow passed its tests, both seed-set runs, existing mixture audits, and metadata-only artifact upload. This validates the software experiment, not the acoustic or perceptual interpretation.


## Matched movement versus source-dominance modulation — measured outcome

The controlled amplitude-modulation renderer extension and paired audit ran in the multi-source ambiguity workflow at commit `c0cec5e7872bddd206fafb275d59fe8cbb57a3f9`. Two independent seed sets were evaluated (16 seeds per condition per set; 80 scenes per set, 160 total). The workflow retained aggregate JSON only. WAVs and per-scene trajectories were temporary; no model was fitted and no threshold was selected.

The renderer now supports bounded per-source sinusoidal amplitude modulation with explicit depth, rate, and phase construction settings. This is a controlled envelope mechanism, not a complete natural-source model. Its construction parameters are recorded in the synthetic truth manifest and are not model features.

| Condition | Median band ILD p90–p10 range (dB), seed A / B | Median absolute frame step (dB), A / B | Median band total variation (dB), A / B | Median inter-frame coherence, A / B |
|---|---:|---:|---:|---:|
| Single stationary source, modulated | 0.00 / 0.00 | 0.000 / 0.000 | 0.0 / 0.0 | 1.000 / 1.000 |
| Single moving source, flat envelope | 16.20 / 16.20 | 0.131 / 0.131 | 41.66 / 41.77 | 0.803 / 0.804 |
| Single moving source, same modulation | 16.18 / 16.18 | 0.141 / 0.140 | 47.71 / 49.81 | 0.815 / 0.815 |
| Two stationary sources, in-phase dominance modulation | 13.71 / 13.75 | 4.937 / 5.006 | 1802.5 / 1799.3 | 0.729 / 0.726 |
| Two stationary sources, opposed-phase dominance modulation | 16.92 / 16.94 | 2.642 / 2.768 | 1165.6 / 1184.5 | 0.715 / 0.715 |

The matched single-moving versus single-stationary-modulated pair showed a positive band-ILD range difference in all 16 pairs in each seed set (median difference ~16.2 dB). This comparison is structurally limited: a single source whose amplitude changes equally in both channels does not change its inter-channel level ratio. It is not a meaningful test of the multi-source dominance confound on its own.

The stationary two-source conditions are the decisive counterexamples. Their bandwise ILD ranges (13.7–16.9 dB) overlap the moving-source range (~16.2 dB), while their temporal step and total-variation summaries are much larger. Thus these aggregate temporal summaries do not cleanly distinguish movement from changing source dominance/interference. The similar patterns across the two seed offsets establish repeatability for these particular synthetic recipes, not generalization to natural recordings.

All conditions had full valid-frame coverage under the numerical support floor. This says only that the rendered frames exceeded the probe's numerical support threshold; it is not a perceptual reliability result.

### Decision

Reject scene-aggregate band ILD range, absolute frame step, total variation, and inter-frame coherence as standalone movement estimates or mixture-confidence signals. Do not add these cues to the production feature schema, fit a classifier, or use them to gate movement estimation. Keep the amplitude-modulation controls and time-frequency probe research-only. The single-source modulation control must not be presented as evidence that source-dominance confounds have been solved.

### Next experiment

The next step should inspect **frame-local, per-frequency trajectories and source-pair counterfactuals**, rather than add another scene-level summary or classifier. Specifically:
- hold both source pans fixed while varying relative envelope depth, phase, and rate independently;
- compare against moving-source trajectories with matched per-source envelopes and matched overall level;
- vary spectral overlap and source correlation while preserving the same pan geometry;
- retain per-band support and robust quantiles, and explicitly mark bins where source interference makes the cue unstable;
- test whether frame-local normalized cross-spectrum/coherence and phase trajectories add information beyond ILD, without assuming that any one cue identifies movement;
- include matched pairs designed to have similar cue trajectories but different construction truth, and report where the problem is non-identifiable.

No feature promotion or threshold selection should follow from this experiment alone. A production estimator would still require independent real-recording and human-reviewed validation; neither is present.


## Frame-local cross-band trajectory audit — measured outcome

The frame-local cross-band trajectory experiment completed on commit `2d442dc9bc8d4908a978aab34882cf3a8398d12c`. Two independent seed sets were run (12 seeds per condition per set; five conditions; 60 scenes per set, 120 total). Only aggregate JSON reports were retained; WAVs and per-scene trajectories were temporary. No model was fitted and no threshold was selected.

| Condition | Median cross-band delta sign agreement, seed A / B | Median absolute band delta (dB), A / B | Median cross-band delta spread (dB), A / B |
|---|---:|---:|---:|
| Single moving broadband source | 1.000 / 1.000 | 0.134 / 0.135 | 0.164 / 0.162 |
| Two stationary, pan-separated broadband-noise sources, opposed envelopes | 0.333 / 0.333 | 3.097 / 2.992 | 12.887 / 13.070 |
| Two stationary, pan-separated broadband-noise sources, in-phase envelopes | 0.333 / 0.333 | 5.197 / 4.911 | 20.345 / 19.200 |
| Duplicate pan-separated broadband-noise recipe (frequency offsets do not affect noise) | 0.333 / 0.333 | 3.097 / 2.992 | 12.887 / 13.070 |
| Two stationary sources, same pan | no usable transitions / no usable transitions | — | — |

All conditions had full valid-frame coverage under the probe's numerical support floor. Each non-degenerate condition produced 279 usable transitions per scene. The same-pan control correctly produced no changing ILD transitions; its null metrics must remain “no evidence,” not be converted to zero-confidence or a movement score.

### Interpretation and decision

This is the first tested cue in this sequence that cleanly separates the specific broadband-moving construction from the tested stationary two-source envelope-dominance constructions: median cross-band sign agreement is 1.0 for the moving source and 0.333 for all three stationary two-source conditions, consistently across both seed sets. The result is promising as a *narrow synthetic diagnostic* and demonstrates why frame-local direction consistency can carry information that scene-aggregate ILD range, step, or total variation lost.

It does **not** establish a general movement detector. The counterfactual set is small and uses a simplified renderer, fixed probe frequencies, fixed modulation settings, and a limited family of source spectra/pan arrangements. Broadband stationary dominance changes with different source correlations, envelope rates/phases, reverberation, moving-plus-static mixtures, frequency-dependent panning, or natural recordings may still produce coherent cross-band signs. The same-pan control is fundamentally unidentifiable from these spatial cues. The statistic is descriptive; no calibrated threshold, error rate, or perceptual meaning has been established.

**Decision:** keep the metric research-only; do not add it to the production feature schema, train a classifier, or use it to gate the current movement estimator. Preserve the result as a candidate cue for a broader adversarial counterfactual suite. The next experiment should vary stationary source envelopes independently (depth, rate, phase), source correlation and relative level, add reverberation and frequency-dependent pan, and include matched moving-plus-static cases across independent held-out seeds. A challenger should only be considered if the separation survives those stressors and a predeclared selective-risk screen.

### Software verification

On this commit, the broad CI workflow, Spatial Synthetic Gold/Silver Learning workflow, and Spatial Multi-source Ambiguity Probe workflow all completed successfully. Linux, Windows, Android NDK, Flutter FFI, and dataset-contract validation passed; macOS was skipped by the workflow. The multi-source workflow also completed both independent frame-local audit runs and uploaded metadata-only reports. This verifies the implementation and reproducibility of the synthetic experiment, not human-perceptual validity or real-recording performance.
