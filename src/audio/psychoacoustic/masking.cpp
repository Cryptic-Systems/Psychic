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

// Schroeder spreading curve in dB as a function of target-minus-masker Bark
// separation. Band centers are used as representative Bark positions.
bool make_schroeder_spreading_candidate(MaskingModelConfig& output) noexcept {
    MaskingModelConfig candidate{};
    for (std::size_t target = 0; target < kBarkBandCount; ++target) {
        const double target_bark = static_cast<double>(target) + 0.5;
        for (std::size_t source = 0; source < kBarkBandCount; ++source) {
            const double source_bark = static_cast<double>(source) + 0.5;
            const double shifted = (target_bark - source_bark) + 0.474;
            const double contribution_db =
                15.81 + 7.5 * shifted -
                17.5 * std::sqrt(1.0 + shifted * shifted);
            const double weight = std::pow(10.0, contribution_db / 10.0);
            if (!std::isfinite(weight) || weight < 0.0) {
                output = MaskingModelConfig{};
                return false;
            }
            candidate.spreading_weights[target * kBarkBandCount + source] = weight;
        }
    }
    // No absolute threshold or tonality-dependent offset is implied.
    output = candidate;
    return true;
}

} // namespace dsp::psychoacoustic
