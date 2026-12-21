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
