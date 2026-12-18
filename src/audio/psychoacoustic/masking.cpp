#include "audio/psychoacoustic/masking.h"

#include <cmath>
#include <limits>

namespace dsp::psychoacoustic {

bool compute_bark_masking_threshold(const BarkBandPower& input,
                                    const MaskingModelConfig& config,
                                    BarkMaskingResult& output) noexcept {
    output = BarkMaskingResult{};
    BarkMaskingResult computed{};
    constexpr std::uint32_t kAllBandsMask =
        (std::uint32_t{1} << kBarkBandCount) - 1u;

    if ((input.valid_mask & ~kAllBandsMask) != 0u ||
        !std::isfinite(config.masker_offset_db)) {
        return false;
    }

    const double masker_gain = std::pow(10.0, config.masker_offset_db / 10.0);
    if (!std::isfinite(masker_gain) || masker_gain < 0.0) return false;

    for (std::size_t i = 0; i < kBarkBandCount; ++i) {
        const double energy = input.power[i];
        const double absolute_threshold = config.absolute_threshold_power[i];
        if (!std::isfinite(energy) || energy < 0.0 ||
            !std::isfinite(absolute_threshold) || absolute_threshold < 0.0) {
            return false;
        }
    }
    for (double weight : config.spreading_weights) {
        if (!std::isfinite(weight) || weight < 0.0) return false;
    }

    for (std::size_t target = 0; target < kBarkBandCount; ++target) {
        const std::uint32_t target_bit = std::uint32_t{1} << target;
        if ((input.valid_mask & target_bit) == 0u) continue;

        double excitation = 0.0;
        for (std::size_t masker = 0; masker < kBarkBandCount; ++masker) {
            const std::uint32_t masker_bit = std::uint32_t{1} << masker;
            if ((input.valid_mask & masker_bit) == 0u) continue;
            const double contribution =
                input.power[masker] *
                config.spreading_weights[target * kBarkBandCount + masker];
            excitation += contribution;
            if (!std::isfinite(excitation)) return false;
        }

        const double masker_threshold = excitation * masker_gain;
        const double threshold =
            config.absolute_threshold_power[target] > masker_threshold
                ? config.absolute_threshold_power[target]
                : masker_threshold;
        if (!std::isfinite(threshold)) return false;

        computed.excitation_power[target] = excitation;
        computed.masking_threshold_power[target] = threshold;
        computed.valid_mask |= target_bit;
    }
    output = computed;
    return true;
}

} // namespace dsp::psychoacoustic
