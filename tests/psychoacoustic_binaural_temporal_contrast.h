#ifndef PSYCHOACOUSTIC_BINAURAL_TEMPORAL_CONTRAST_H
#define PSYCHOACOUSTIC_BINAURAL_TEMPORAL_CONTRAST_H

#include "psychoacoustic_binaural_better_ear.h"
#include "psychoacoustic_binaural_cues.h"

namespace dsp::psychoacoustic::research {

enum class BinauralTemporalContrastStatus : unsigned char {
    valid,
    target_unavailable,
    masker_unavailable,
    invalid_input,
    alignment_mismatch
};

struct BinauralTemporalContrastConfig {
    BinauralCueConfig cue{};
    BinauralInputConfig input_validation{};
};

struct BinauralTemporalContrastResult {
    BinauralTemporalContrastStatus status =
        BinauralTemporalContrastStatus::invalid_input;
    BinauralItdResult target{};
    BinauralItdResult masker{};
    // Positive means target's estimated lag is greater than masker's.
    double signed_lag_separation_samples = 0.0;
    double absolute_lag_separation_samples = 0.0;
    // Difference in absolute peak-correlation magnitude: target minus masker.
    double peak_magnitude_contrast = 0.0;
};

// Research-only comparison descriptor. It reuses the bounded ITD
// cross-correlation primitive independently on target and masker; it is a
// separate comparison axis, not an independent estimator or masking-release
// score. Both components must be explicitly supplied and time-aligned.
bool estimate_binaural_temporal_contrast(
    const BinauralMaskingInput& input,
    const BinauralTemporalContrastConfig& config,
    BinauralTemporalContrastResult& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
