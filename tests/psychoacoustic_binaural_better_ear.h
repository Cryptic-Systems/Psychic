#ifndef PSYCHOACOUSTIC_BINAURAL_BETTER_EAR_H
#define PSYCHOACOUSTIC_BINAURAL_BETTER_EAR_H

#include "psychoacoustic_binaural_input.h"

namespace dsp::psychoacoustic::research {

enum class BinauralBetterEarStatus : unsigned char {
    valid,
    low_target_energy,
    low_masker_energy,
    alignment_uncertain,
    invalid_input,
    numerical_failure
};

enum class BinauralBetterEarChannel : unsigned char {
    left,
    right
};

// Target and masker are separate, already-decomposed stereo components.
// Each pair is non-owning and must remain unchanged during offline evaluation.
struct BinauralMaskingInput {
    BinauralPairedInput target;
    BinauralPairedInput masker;
};

struct BinauralBetterEarConfig {
    BinauralInputConfig input_validation{};
    double minimum_mean_square = 1.0e-20;
};

struct BinauralBetterEarResult {
    BinauralBetterEarStatus status = BinauralBetterEarStatus::invalid_input;
    double left_target_mean_square = 0.0;
    double right_target_mean_square = 0.0;
    double left_masker_mean_square = 0.0;
    double right_masker_mean_square = 0.0;
    double left_snr_db = 0.0;
    double right_snr_db = 0.0;
    BinauralBetterEarChannel better_ear = BinauralBetterEarChannel::left;
    double better_ear_snr_db = 0.0;
};

// Computes per-ear target-to-masker ratios and returns the larger SNR as the
// better-ear baseline. Inputs must share a frame window and be aligned across
// both ears and between target/masker. This is a model descriptor, not a
// perceptual threshold or binaural masking-release estimate.
bool estimate_binaural_better_ear(
    const BinauralMaskingInput& input,
    const BinauralBetterEarConfig& config,
    BinauralBetterEarResult& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
