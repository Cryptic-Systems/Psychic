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
    double masker_offset_db = 0.0;
};

// Excitation and threshold are linear mean-square power quantities. The
// absolute-threshold contribution is separate from masker excitation.
struct BarkMaskingResult {
    std::array<double, kBarkBandCount> excitation_power{};
    std::array<double, kBarkBandCount> masking_threshold_power{};
    std::uint32_t valid_mask = 0;
};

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
