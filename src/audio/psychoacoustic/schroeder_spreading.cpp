#include "audio/psychoacoustic/masking.h"

#include <cmath>

namespace dsp::psychoacoustic {
namespace {

double schroeder_spreading_db(double bark_separation) noexcept {
    const double shifted = bark_separation + 0.474;
    return 15.81 + 7.5 * shifted -
           17.5 * std::sqrt(1.0 + shifted * shifted);
}

} // namespace

bool make_schroeder_spreading_candidate(MaskingModelConfig& output) noexcept {
    MaskingModelConfig candidate{};

    for (std::size_t target = 0; target < kBarkBandCount; ++target) {
        const double target_bark = static_cast<double>(target) + 0.5;
        for (std::size_t source = 0; source < kBarkBandCount; ++source) {
            const double source_bark = static_cast<double>(source) + 0.5;
            const double separation = target_bark - source_bark;
            const double contribution_db = schroeder_spreading_db(separation);
            const double weight = std::pow(10.0, contribution_db / 10.0);
            if (!std::isfinite(weight) || weight < 0.0) {
                output = MaskingModelConfig{};
                return false;
            }
            candidate.spreading_weights[target * kBarkBandCount + source] = weight;
        }
    }

    // This candidate contains relative spreading only. It deliberately has no
    // absolute-hearing-threshold or tonality-dependent offset calibration.
    output = candidate;
    return true;
}

} // namespace dsp::psychoacoustic
