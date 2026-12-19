#ifndef PSYCHOACOUSTIC_BINAURAL_EC_H
#define PSYCHOACOUSTIC_BINAURAL_EC_H

#include "psychoacoustic_binaural_better_ear.h"

namespace dsp::psychoacoustic::research {

enum class BinauralEcStatus : unsigned char {
    valid,
    low_target_energy,
    low_masker_energy,
    alignment_uncertain,
    invalid_input,
    numerical_failure
};

enum class BinauralEcReference : unsigned char {
    left,
    right
};

struct BinauralEcConfig {
    BinauralBetterEarConfig better_ear{};
    std::size_t maximum_delay_samples = 8u;
    double minimum_gain = 0.25;
    double maximum_gain = 4.0;
    double internal_noise_mean_square = 1.0e-12;
    double maximum_absolute_release_db = 24.0;
};

struct BinauralEcResult {
    BinauralEcStatus status = BinauralEcStatus::invalid_input;
    BinauralEcReference reference = BinauralEcReference::left;
    // Positive delay means the right channel is delayed relative to left.
    int equalization_delay_samples = 0;
    double equalization_gain = 1.0;
    double masker_residual_mean_square = 0.0;
    double target_residual_mean_square = 0.0;
    double effective_masker_mean_square = 0.0;
    double candidate_snr_db = 0.0;
    double better_ear_snr_db = 0.0;
    double release_db = 0.0;
    bool release_saturated = false;
    // True when the selected fit touches a configured search boundary.
    bool delay_search_saturated = false;
    bool gain_saturated = false;
};

// Research-only integer-delay, positive-gain EC candidate. The masker alone
// determines equalization; the same transform is applied to target and masker.
// This is a bounded candidate descriptor, not a perceptually calibrated BMLD.
bool estimate_binaural_ec(
    const BinauralMaskingInput& input,
    const BinauralEcConfig& config,
    BinauralEcResult& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
