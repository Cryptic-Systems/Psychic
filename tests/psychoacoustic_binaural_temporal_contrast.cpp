#include "psychoacoustic_binaural_temporal_contrast.h"

#include <cmath>

namespace dsp::psychoacoustic::research {

bool estimate_binaural_temporal_contrast(
    const BinauralMaskingInput& input,
    const BinauralTemporalContrastConfig& config,
    BinauralTemporalContrastResult& output) noexcept {
    output = BinauralTemporalContrastResult{};

    BinauralInputValidation target_validation{}, masker_validation{};
    const bool target_input_valid = validate_binaural_input(
        input.target, config.input_validation, target_validation);
    const bool masker_input_valid = validate_binaural_input(
        input.masker, config.input_validation, masker_validation);
    if (!target_input_valid || !masker_input_valid) {
        output.status = BinauralTemporalContrastStatus::invalid_input;
        return false;
    }
    // The validator returns true for alignment_uncertain by contract. Preserve
    // that distinction here: a valid-but-uncertain pair is a timing mismatch,
    // not malformed input.
    if (target_validation.status != BinauralInputStatus::valid ||
        masker_validation.status != BinauralInputStatus::valid) {
        output.status = BinauralTemporalContrastStatus::alignment_mismatch;
        return false;
    }

    const double rate_scale = target_validation.sample_rate_hz >
            masker_validation.sample_rate_hz
        ? target_validation.sample_rate_hz
        : masker_validation.sample_rate_hz;
    const double rate_error = std::fabs(target_validation.sample_rate_hz -
                                         masker_validation.sample_rate_hz);
    const double allowed_rate_error =
        config.input_validation.sample_rate_relative_tolerance * rate_scale;
    const double target_offset =
        input.target.right_start_time_seconds -
        input.target.left_start_time_seconds;
    const double masker_offset =
        input.masker.right_start_time_seconds -
        input.masker.left_start_time_seconds;
    const double offset_error = std::fabs(target_offset - masker_offset);
    const double target_masker_left_window_error = std::fabs(
        input.target.left_start_time_seconds -
        input.masker.left_start_time_seconds);
    const double target_masker_right_window_error = std::fabs(
        input.target.right_start_time_seconds -
        input.masker.right_start_time_seconds);
    const double combined_uncertainty =
        input.target.alignment_uncertainty_seconds +
        input.masker.alignment_uncertainty_seconds;
    const double maximum_alignment_error =
        config.input_validation.maximum_alignment_error_seconds;
    if (input.target.frame_count != input.masker.frame_count ||
        rate_error > allowed_rate_error ||
        offset_error + combined_uncertainty > maximum_alignment_error ||
        target_masker_left_window_error + combined_uncertainty >
            maximum_alignment_error ||
        target_masker_right_window_error + combined_uncertainty >
            maximum_alignment_error) {
        output.status = BinauralTemporalContrastStatus::alignment_mismatch;
        return false;
    }

    const bool target_valid = estimate_binaural_itd(
        input.target, config.cue, output.target);
    const bool masker_valid = estimate_binaural_itd(
        input.masker, config.cue, output.masker);
    if (!target_valid) {
        output.status = BinauralTemporalContrastStatus::target_unavailable;
        return false;
    }
    if (!masker_valid) {
        output.status = BinauralTemporalContrastStatus::masker_unavailable;
        return false;
    }

    output.signed_lag_separation_samples =
        (output.target.fractional_refinement_valid
             ? output.target.fractional_lag_samples
             : static_cast<double>(output.target.lag_samples)) -
        (output.masker.fractional_refinement_valid
             ? output.masker.fractional_lag_samples
             : static_cast<double>(output.masker.lag_samples));
    output.absolute_lag_separation_samples =
        std::fabs(output.signed_lag_separation_samples);
    output.peak_magnitude_contrast =
        std::fabs(output.target.peak_correlation) -
        std::fabs(output.masker.peak_correlation);
    if (!std::isfinite(output.signed_lag_separation_samples) ||
        !std::isfinite(output.absolute_lag_separation_samples) ||
        !std::isfinite(output.peak_magnitude_contrast)) {
        output.status = BinauralTemporalContrastStatus::invalid_input;
        return false;
    }
    output.status = BinauralTemporalContrastStatus::valid;
    return true;
}

} // namespace dsp::psychoacoustic::research
