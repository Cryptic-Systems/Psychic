#ifndef DSP_PSYCHOACOUSTIC_MASKING_H
#define DSP_PSYCHOACOUSTIC_MASKING_H

#include "audio/psychoacoustic/bark_bands.h"

#include <array>
#include <cstdint>

namespace dsp::psychoacoustic {

// Coefficients are energy-domain transfer weights from a masker band (column)
// into a maskee band's excitation estimate (row). They are deliberately
// caller-supplied: this module does not claim an uncalibrated default matrix.
struct MaskingModelConfig {
    std::array<double, kBarkBandCount * kBarkBandCount> spreading_weights{};
    std::array<double, kBarkBandCount> absolute_threshold_power{};
    // Optional per-source-masker power adjustments in dB. Zero means no
    // adjustment. A future calibrated estimator may populate these values;
    // this module does not infer them from signal level.
    std::array<double, kBarkBandCount> masker_strength_db{};
    double masker_offset_db = 0.0;
};

// Excitation and threshold are linear mean-square power quantities. The
// absolute-threshold contribution is separate from masker excitation.
struct BarkMaskingResult {
    std::array<double, kBarkBandCount> excitation_power{};
    std::array<double, kBarkBandCount> masking_threshold_power{};
    std::uint32_t valid_mask = 0;
};

// Builds a research candidate from the published Schroeder Bark-domain
// spreading curve. Each nominal band is represented at its Bark center
// (i + 0.5); separation is target_maskee minus source_masker. The dB curve is
// converted to relative linear-power weights with 10^(dB/10).
//
// This is an equation-derived candidate, not an absolute hearing threshold,
// acoustic calibration, or perceptually validated preset. It leaves the
// absolute threshold and masker offset at zero. No allocation or I/O.
bool make_schroeder_spreading_candidate(MaskingModelConfig& output) noexcept;

// Builds a finite-band candidate by averaging the Schroeder linear-power
// spreading curve over each pair of unit-width Bark intervals. Uniform
// within-band weighting is assumed; this is still a research candidate, not
// a calibrated or perceptually validated preset. Absolute threshold and
// masker offset remain zero. No allocation or I/O.
bool make_schroeder_spreading_band_integrated_candidate(
    MaskingModelConfig& output) noexcept;

// Computes a static, simultaneous-masking threshold estimate. The matrix is
// directional: weights[target_maskee][source_masker]. The result is the
// maximum of absolute_threshold_power and offset-adjusted summed excitation.
// Unsupported target bands remain invalid. Invalid inputs/configuration reset
// output and return false. No allocation, I/O, or mutable global state.
bool compute_bark_masking_threshold(const BarkBandPower& input,
                                    const MaskingModelConfig& config,
                                    BarkMaskingResult& output) noexcept;

} // namespace dsp::psychoacoustic

#endif
