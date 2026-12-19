# Psychoacoustic Calibration and Provenance Contract

Status: research contract; no calibrated parameter preset is approved.

## Why this contract exists

The current masking implementation accepts a directional 24x24 energy-domain spreading matrix, a 24-element absolute-threshold power vector, and a masker offset. These values are mathematically executable, but their presence does not establish that they represent human hearing.

Every future parameter set must be traceable to a source, an equation or dataset, a unit convention, and a documented conversion into this implementation's representation. A parameter set without that record is rejected from calibrated use and may only be labelled illustrative.

## Non-interchangeable level domains

The analyzer currently produces normalized digital PCM power. Its dBFS convention is digital full-scale referenced; it is not sound pressure level.

- **dBFS** describes a digital signal relative to the chosen full-scale convention.
- **dB SPL** describes acoustic pressure relative to 20 µPa at a specified measurement position.
- **Phon** is a loudness-level quantity, not a substitute for dB SPL or dBFS.
- **Linear power** in the current Bark implementation is normalized digital mean-square power unless a future API explicitly states otherwise.

An absolute hearing threshold specified in dB SPL must not be copied into the absolute-threshold power vector as if it were dBFS. A calibrated mapping requires a defined transducer, gain/volume state, playback or capture path, sample format, measurement position, and calibration procedure. For a fixed calibrated path, a documented offset may map digital level to SPL; that offset is path-specific and must not be assumed portable between devices or configurations.

The calibration record must state whether it applies to a capture chain, a playback chain, or a defined electroacoustic loop. It must also state the reference signal, measurement instrument, measurement position, bandwidth, weighting, and uncertainty. If those conditions are unknown, absolute-threshold comparison is unavailable and the model must report that limitation rather than fabricate a threshold.

## Parameter-set provenance record

Each proposed preset must ship with a machine-readable or equivalent reviewed record containing all of the following:

| Field | Requirement |
|---|---|
| preset_id, version | Stable identifier and semantic version |
| status | illustrative, research_candidate, calibrated, or retired |
| source_citation | Full bibliographic citation, stable URL/DOI, edition/version, relevant pages/equations |
| source_type | Experimental data, peer-reviewed model, standard, or derived implementation |
| model_family | E.g. level-independent spreading, level-dependent spreading, tonal/noise-specific |
| equations | Exact equation identifiers and sign/direction conventions |
| frequency_scale | Bark definition and exact frequency-to-Bark mapping |
| band_convention | Band edges, center/representative Bark values, integration/discretization method |
| input_units | Linear power, dB SPL, dBFS, or another explicitly defined unit |
| output_units | Units of excitation, masking threshold, and absolute threshold |
| normalization | Reference level, transform normalization, and any sum/peak normalization |
| direction | Explicit meaning of target/maskee and source/masker matrix indices |
| offset_semantics | Whether offset is added/subtracted in dB and whether it is global or band-/masker-dependent |
| calibration | Calibration method, signal chain, date/version, measurement conditions, uncertainty; or explicit not_available |
| valid_domain | Level, frequency, sample-rate, signal-class, and listening-condition limits |
| conversion_method | Reproducible derivation from source equations/data to the 24x24 energy-domain matrix and threshold vector |
| validation | Unit tests, independent numerical checks, and perceptual evidence kept as separate claims |
| limitations | Known omissions and unsupported conditions |
| license | Source/data/code license and permission status for redistribution |

A preset may not be marked calibrated solely because it reproduces a published equation. Calibration additionally requires the correct units and signal-chain mapping. Perceptual validation requires suitable listening/detection experiments; numerical agreement with a paper's equation is not perceptual validation.

## Candidate model families and source notes

### Level-independent Schroeder spreading function

Najaf-Zadeh and Kabal describe a Bark-domain simultaneous-masking pipeline using the Schroeder spreading function:

SpFn(z) = 15.81 + 7.5(z + 0.474) - 17.5 sqrt(1 + (z + 0.474)^2) dB.

They describe convolving the Bark energy spectrum with the spreading function, applying a tonality-dependent offset, and comparing the result with a hearing threshold. Their paper is *Perceptual Coding of Narrow-Band Audio Signals at Low Rates*, IEEE Transactions on Audio, Speech, and Language Processing, vol. 14, no. 2, March 2006, pp. 609–619, DOI: 10.1109/TSA.2005.855827.

This is a **candidate model family**, not an approved coefficient preset for Psychic. The published pipeline's transform, band representation, offset logic, and hearing-threshold handling must be reconciled with Psychic's 24 one-Bark bands and linear-power API. The dB spreading curve must be converted to linear power with a documented reference and discretization; it must not be copied directly as energy weights without defining that conversion.

### Level-dependent and masker-class-dependent models

Published approaches also use spreading functions that depend on masker level, Bark separation, and whether the masker is tonal or noise-like. These are not equivalent to a single fixed matrix. A fixed spreading_weights[target][source] matrix cannot express level-dependent coefficients unless the matrix is regenerated outside the audio callback for each operating region, or the API is deliberately extended to accept a richer model.

Do not collapse tonal and noise masker behaviour into one matrix and describe it as a complete auditory masking model. Tonality estimation and its uncertainty must be separate, explicit model inputs if this family is pursued.

### Absolute threshold and equal-loudness standards

ISO 226:2023 specifies normal equal-loudness-level contours for pure continuous tones under defined free-field, frontal-incidence, binaural listening conditions and a specified listener population. It is not, by itself, a simultaneous-masking spreading function, a generic music masking threshold, or a calibration from digital full scale to dB SPL.

Any use of ISO 226 data requires checking the standard's scope, edition, data access and licensing conditions. Do not copy standard tables into the repository without confirming redistribution permission. A threshold-of-hearing model and an equal-loudness contour are related but distinct concepts; the intended quantity and derivation must be stated.

## Conversion and validation gates

Before a candidate can populate MaskingModelConfig as a research preset:

1. Freeze the exact source equation and citation, including edition and equation number.
2. Define whether the source curve is an excitation-level contribution or a masking-threshold contribution.
3. Define Bark coordinate sign: delta = target_maskee_bark - source_masker_bark.
4. Derive the finite 24x24 matrix using the actual band geometry. Document representative Bark positions or integrate over band intervals; do not silently assume point samples are exact band integrals.
5. Convert dB contributions to linear power with an explicit reference and confirm the matrix's energy summation convention.
6. Confirm offset sign and units. A negative dB threshold offset becomes a power multiplier below one.
7. Keep absolute threshold disabled unless the signal chain has a valid acoustic calibration and the threshold data's listening conditions are applicable.
8. Compare the implementation against an independent slow reference calculation over deterministic synthetic spectra, including asymmetric masker/maskee pairs and boundary Bark separations.
9. Label equation reproduction, calibration, and human perceptual validation as three separate evidence levels.
10. Keep all outputs diagnostic/shadow-only until perceptual evaluation supports the intended use.

No default values are introduced by this document. A missing or invalid provenance record is a hard reason not to call a preset calibrated.

## Initial bibliography

- Najaf-Zadeh, H. and Kabal, P. (2006). *Perceptual Coding of Narrow-Band Audio Signals at Low Rates*. IEEE Transactions on Audio, Speech, and Language Processing, 14(2), 609–619. DOI: [10.1109/TSA.2005.855827](https://doi.org/10.1109/TSA.2005.855827). The paper presents a Schroeder spreading function within a specific Bark-domain coder and discusses tonality-dependent offsets and hearing-threshold comparison.
- ISO 226:2023. *Acoustics — Normal equal-loudness-level contours*, Edition 3. [ISO standard page](https://www.iso.org/standard/83117.html). Its scope and listening conditions must be respected; it is not a generic digital masking preset.

### Level-dependent spreading research references

A separate literature-review record compares two published triangular candidates and records their units, sign conventions, limitations, and implementation gates: [Level-Dependent Spreading Research](PSYCHOACOUSTIC_LEVEL_DEPENDENT_SPREADING_RESEARCH.md). The two-slope Bark approximation described by Bosi and Goldberg explicitly takes masker level in dB SPL. The NTIA WASPAA 1995 candidate additionally depends on masker frequency. Neither can be driven by normalized PCM power without a documented electroacoustic calibration. These are research candidates only; no coefficients are approved.

### Acoustic calibration contract

The companion [Acoustic Calibration Contract](PSYCHOACOUSTIC_ACOUSTIC_CALIBRATION_CONTRACT.md) defines the proposed profile metadata, unit conversion semantics, invalidation rules, uncertainty handling, and implementation gates. It is a design document only; no SPL conversion is implemented.
