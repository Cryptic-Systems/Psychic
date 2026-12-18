#include "audio/psychoacoustic/masking.h"

#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>

using namespace dsp::psychoacoustic;

namespace {
bool near(double a, double b, double tolerance = 1e-12) {
    return std::abs(a - b) <= tolerance;
}
}

int main() {
    BarkPowerDoesNotExist:
    BarkBandPower input{};
    input.valid_mask = (std::uint32_t{1} << 2) |
                       (std::uint32_t{1} << 3) |
                       (std::uint32_t{1} << 4);
    input.power[2] = 2.0;
    input.power[3] = 3.0;
    input.power[4] = 5.0;

    MaskingModelConfig config{};
    // Deliberately asymmetric: source band 2 contributes to target 3,
    // while source band 3 has a different effect on target 2.
    config.spreading_weights[3 * kBarkBandCount + 2] = 0.25;
    config.spreading_weights[2 * kBarkBandCount + 3] = 0.5;
    config.spreading_weights[4 * kBarkBandCount + 2] = 1.0;
    config.spreading_weights[4 * kBarkBandCount + 3] = 2.0;
    config.absolute_threshold_power[2] = 4.0;
    config.absolute_threshold_power[3] = 0.1;
    config.absolute_threshold_power[4] = 0.2;
    config.masker_offset_db = 10.0;

    BarkMaskingResult result{};
    assert(compute_bark_masking_threshold(input, config, result));
    assert(result.valid_mask == input.valid_mask);
    assert(near(result.excitation_power[2], 1.5));
    assert(near(result.excitation_power[3], 0.5));
    assert(near(result.excitation_power[4], 8.0));
    // +10 dB is a 10x power multiplier.
    assert(near(result.masking_threshold_power[2], 15.0)); // excitation > ATH
    assert(near(result.masking_threshold_power[3], 5.0));
    assert(near(result.masking_threshold_power[4], 80.0));

    // Absolute threshold dominates when no masker contributes.
    MaskingModelConfig absolute_only{};
    absolute_only.absolute_threshold_power[3] = 0.75;
    BarkMaskingResult absolute_result{};
    BarkBandPower one_band{};
    one_band.valid_mask = std::uint32_t{1} << 3;
    assert(compute_bark_masking_threshold(one_band, absolute_only, absolute_result));
    assert(absolute_result.valid_mask == (std::uint32_t{1} << 3));
    assert(absolute_result.excitation_power[3] == 0.0);
    assert(near(absolute_result.masking_threshold_power[3], 0.75));

    // Invalid source bands do not contribute, even if their stored values are nonzero.
    BarkBandPower partial{};
    partial.valid_mask = std::uint32_t{1} << 3;
    partial.power[2] = 100.0;
    partial.power[3] = 2.0;
    MaskingModelConfig partial_config{};
    partial_config.spreading_weights[3 * kBarkBandCount + 2] = 1.0;
    partial_config.spreading_weights[3 * kBarkBandCount + 3] = 0.5;
    BarkMaskingResult partial_result{};
    assert(compute_bark_masking_threshold(partial, partial_config, partial_result));
    assert(near(partial_result.excitation_power[3], 1.0));

    // Zero offset is identity in the power domain.
    config.masker_offset_db = 0.0;
    BarkMaskingResult zero_offset{};
    assert(compute_bark_masking_threshold(input, config, zero_offset));
    assert(near(zero_offset.masking_threshold_power[3], 0.5));

    // Malformed configuration and feature values fail closed.
    config.spreading_weights[0] = -1.0;
    assert(!compute_bark_masking_threshold(input, config, result));
    assert(result.valid_mask == 0u);
    config.spreading_weights[0] = std::numeric_limits<double>::quiet_NaN();
    assert(!compute_bark_masking_threshold(input, config, result));
    config.spreading_weights[0] = 0.0;
    config.masker_offset_db = std::numeric_limits<double>::infinity();
    assert(!compute_bark_masking_threshold(input, config, result));

    config.masker_offset_db = 0.0;
    input.power[2] = -1.0;
    assert(!compute_bark_masking_threshold(input, config, result));
    assert(result.valid_mask == 0u);

    BarkBandPower invalid_mask{};
    invalid_mask.valid_mask = std::uint32_t{1} << 31;
    assert(!compute_bark_masking_threshold(invalid_mask, config, result));

    return 0;
}
