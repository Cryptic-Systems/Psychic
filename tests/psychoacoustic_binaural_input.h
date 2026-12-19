#ifndef PSYCHOACOUSTIC_BINAURAL_INPUT_H
#define PSYCHOACOUSTIC_BINAURAL_INPUT_H

#include <cstddef>
#include <cstdint>

namespace dsp::psychoacoustic::research {

enum class BinauralChannelPolarity : std::uint8_t {
    positive = 0,
    inverted = 1,
    unknown = 2
};

enum class BinauralInputStatus : std::uint8_t {
    valid,
    alignment_uncertain,
    invalid_input
};

// Non-owning, synchronized-by-contract mono channel views. Both sample arrays
// must remain alive and unchanged for the duration of the offline evaluation.
struct BinauralPairedInput {
    const float* left_samples = nullptr;
    const float* right_samples = nullptr;
    std::size_t frame_count = 0u;
    double left_sample_rate_hz = 0.0;
    double right_sample_rate_hz = 0.0;
    double left_start_time_seconds = 0.0;
    double right_start_time_seconds = 0.0;
    double alignment_uncertainty_seconds = 0.0;
    BinauralChannelPolarity left_polarity = BinauralChannelPolarity::positive;
    BinauralChannelPolarity right_polarity = BinauralChannelPolarity::positive;
};

struct BinauralInputConfig {
    std::size_t minimum_frame_count = 2u;
    double maximum_alignment_error_seconds = 1.0e-6;
    double sample_rate_relative_tolerance = 1.0e-9;
};

struct BinauralInputValidation {
    BinauralInputStatus status = BinauralInputStatus::invalid_input;
    double sample_rate_hz = 0.0;
    double signed_interaural_start_offset_seconds = 0.0;
    double maximum_absolute_alignment_error_seconds = 0.0;
};

// Validates metadata and finite sample values. This is an offline/worker-side
// bounded scan, not an audio-callback operation. Alignment uncertainty that
// exceeds the configured tolerance is reported, never silently corrected.
bool validate_binaural_input(
    const BinauralPairedInput& input,
    const BinauralInputConfig& config,
    BinauralInputValidation& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
