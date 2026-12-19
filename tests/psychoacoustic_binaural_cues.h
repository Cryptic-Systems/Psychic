#ifndef PSYCHOACOUSTIC_BINAURAL_CUES_H
#define PSYCHOACOUSTIC_BINAURAL_CUES_H

#include "psychoacoustic_binaural_input.h"

namespace dsp::psychoacoustic::research {

enum class BinauralCueStatus : unsigned char {
    valid,
    low_energy,
    weak_correlation,
    insufficient_data,
    ambiguous_peak,
    invalid_input,
    numerical_failure
};

struct BinauralCueConfig {
    double minimum_mean_square = 1.0e-20;
    std::size_t maximum_itd_lag_samples = 24u;
    double minimum_itd_peak_correlation = 0.10;
    double itd_ambiguity_ratio = 0.98;
};

struct BinauralIldResult {
    BinauralCueStatus status = BinauralCueStatus::invalid_input;
    double left_mean_square = 0.0;
    double right_mean_square = 0.0;
    double ild_db = 0.0; // 10*log10(left power / right power).
};

struct BinauralItdResult {
    BinauralCueStatus status = BinauralCueStatus::invalid_input;
    int lag_samples = 0; // Positive means the right channel is delayed.
    double delay_seconds = 0.0; // Integer sample-domain delay; excludes timestamp offset.
    double fractional_lag_samples = 0.0; // Parabolic refinement; may be unavailable at search boundary.
    double fractional_delay_seconds = 0.0;
    bool fractional_refinement_valid = false;
    double signed_channel_start_offset_seconds = 0.0; // Right start minus left start.
    double peak_correlation = 0.0; // Signed; magnitude selects the peak.
};

struct BinauralCoherenceResult {
    BinauralCueStatus status = BinauralCueStatus::invalid_input;
    double zero_lag_correlation = 0.0; // Signed and bounded to [-1, 1].
};

bool estimate_binaural_ild(
    const BinauralPairedInput& input, const BinauralCueConfig& config,
    BinauralIldResult& output) noexcept;

bool estimate_binaural_itd(
    const BinauralPairedInput& input, const BinauralCueConfig& config,
    BinauralItdResult& output) noexcept;

bool estimate_interaural_coherence(
    const BinauralPairedInput& input, const BinauralCueConfig& config,
    BinauralCoherenceResult& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
