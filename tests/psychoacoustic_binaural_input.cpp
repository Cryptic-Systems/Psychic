#include "psychoacoustic_binaural_input.h"

#include <cmath>

namespace dsp::psychoacoustic::research {

bool validate_binaural_input(
    const BinauralPairedInput& input,
    const BinauralInputConfig& config,
    BinauralInputValidation& output) noexcept {
    output = BinauralInputValidation{};

    if (input.left_samples == nullptr || input.right_samples == nullptr ||
        input.frame_count < config.minimum_frame_count ||
        config.minimum_frame_count < 2u ||
        !std::isfinite(input.left_sample_rate_hz) ||
        !std::isfinite(input.right_sample_rate_hz) ||
        input.left_sample_rate_hz <= 0.0 ||
        input.right_sample_rate_hz <= 0.0 ||
        !std::isfinite(config.sample_rate_relative_tolerance) ||
        config.sample_rate_relative_tolerance < 0.0 ||
        !std::isfinite(config.maximum_alignment_error_seconds) ||
        config.maximum_alignment_error_seconds < 0.0 ||
        !std::isfinite(input.left_start_time_seconds) ||
        !std::isfinite(input.right_start_time_seconds) ||
        !std::isfinite(input.alignment_uncertainty_seconds) ||
        input.alignment_uncertainty_seconds < 0.0 ||
        input.left_polarity == BinauralChannelPolarity::unknown ||
        input.right_polarity == BinauralChannelPolarity::unknown ||
        static_cast<unsigned>(input.left_polarity) >
            static_cast<unsigned>(BinauralChannelPolarity::unknown) ||
        static_cast<unsigned>(input.right_polarity) >
            static_cast<unsigned>(BinauralChannelPolarity::unknown)) {
        output.status = BinauralInputStatus::invalid_input;
        return false;
    }

    const double rate_scale = input.left_sample_rate_hz > input.right_sample_rate_hz
        ? input.left_sample_rate_hz : input.right_sample_rate_hz;
    const double rate_difference = std::fabs(
        input.left_sample_rate_hz - input.right_sample_rate_hz);
    if (rate_difference > config.sample_rate_relative_tolerance * rate_scale) {
        output.status = BinauralInputStatus::invalid_input;
        return false;
    }

    for (std::size_t i = 0; i < input.frame_count; ++i) {
        if (!std::isfinite(input.left_samples[i]) ||
            !std::isfinite(input.right_samples[i])) {
            output.status = BinauralInputStatus::invalid_input;
            return false;
        }
    }

    const double offset = input.right_start_time_seconds -
                          input.left_start_time_seconds;
    const double absolute_offset = std::fabs(offset);
    const double worst_case_alignment =
        absolute_offset + input.alignment_uncertainty_seconds;
    if (!std::isfinite(offset) || !std::isfinite(worst_case_alignment)) {
        output.status = BinauralInputStatus::invalid_input;
        return false;
    }

    output.sample_rate_hz =
        0.5 * input.left_sample_rate_hz + 0.5 * input.right_sample_rate_hz;
    output.signed_interaural_start_offset_seconds = offset;
    output.maximum_absolute_alignment_error_seconds = worst_case_alignment;
    output.status = worst_case_alignment <= config.maximum_alignment_error_seconds
        ? BinauralInputStatus::valid
        : BinauralInputStatus::alignment_uncertain;
    return true;
}

} // namespace dsp::psychoacoustic::research
