#include "psychoacoustic_binaural_better_ear.h"

#include <cmath>

namespace dsp::psychoacoustic::research {
namespace {

double mean_square(const float* samples, std::size_t count) noexcept {
    double sum = 0.0;
    for (std::size_t i = 0; i < count; ++i) {
        const double value = static_cast<double>(samples[i]);
        sum += value * value;
    }
    return sum / static_cast<double>(count);
}

bool finite_nonnegative(double value) noexcept {
    return std::isfinite(value) && value >= 0.0;
}

} // namespace

bool estimate_binaural_better_ear(
    const BinauralMaskingInput& input,
    const BinauralBetterEarConfig& config,
    BinauralBetterEarResult& output) noexcept {
    output = BinauralBetterEarResult{};

    if (!std::isfinite(config.minimum_mean_square) ||
        config.minimum_mean_square <= 0.0) {
        output.status = BinauralBetterEarStatus::invalid_input;
        return false;
    }

    BinauralInputValidation target_validation{};
    BinauralInputValidation masker_validation{};
    const bool target_valid = validate_binaural_input(
        input.target, config.input_validation, target_validation);
    const bool masker_valid = validate_binaural_input(
        input.masker, config.input_validation, masker_validation);
    if (!target_valid || !masker_valid ||
        target_validation.status != BinauralInputStatus::valid ||
        masker_validation.status != BinauralInputStatus::valid) {
        const bool alignment_problem =
            target_validation.status == BinauralInputStatus::alignment_uncertain ||
            masker_validation.status == BinauralInputStatus::alignment_uncertain;
        output.status = alignment_problem
            ? BinauralBetterEarStatus::alignment_uncertain
            : BinauralBetterEarStatus::invalid_input;
        return false;
    }

    if (input.target.frame_count != input.masker.frame_count ||
        std::fabs(target_validation.sample_rate_hz -
                  masker_validation.sample_rate_hz) >
            config.input_validation.sample_rate_relative_tolerance *
            (target_validation.sample_rate_hz > masker_validation.sample_rate_hz
                ? target_validation.sample_rate_hz : masker_validation.sample_rate_hz)) {
        output.status = BinauralBetterEarStatus::invalid_input;
        return false;
    }

    const double max_alignment =
        config.input_validation.maximum_alignment_error_seconds;
    const double left_component_offset =
        input.target.left_start_time_seconds -
        input.masker.left_start_time_seconds;
    const double right_component_offset =
        input.target.right_start_time_seconds -
        input.masker.right_start_time_seconds;
    const double left_component_error =
        std::fabs(left_component_offset) +
        input.target.alignment_uncertainty_seconds +
        input.masker.alignment_uncertainty_seconds;
    const double right_component_error =
        std::fabs(right_component_offset) +
        input.target.alignment_uncertainty_seconds +
        input.masker.alignment_uncertainty_seconds;
    if (!std::isfinite(left_component_error) ||
        !std::isfinite(right_component_error) ||
        left_component_error > max_alignment ||
        right_component_error > max_alignment) {
        output.status = BinauralBetterEarStatus::alignment_uncertain;
        return false;
    }

    const std::size_t count = input.target.frame_count;
    output.left_target_mean_square =
        mean_square(input.target.left_samples, count);
    output.right_target_mean_square =
        mean_square(input.target.right_samples, count);
    output.left_masker_mean_square =
        mean_square(input.masker.left_samples, count);
    output.right_masker_mean_square =
        mean_square(input.masker.right_samples, count);

    if (!finite_nonnegative(output.left_target_mean_square) ||
        !finite_nonnegative(output.right_target_mean_square) ||
        !finite_nonnegative(output.left_masker_mean_square) ||
        !finite_nonnegative(output.right_masker_mean_square)) {
        output.status = BinauralBetterEarStatus::numerical_failure;
        return false;
    }

    if (output.left_target_mean_square < config.minimum_mean_square ||
        output.right_target_mean_square < config.minimum_mean_square) {
        output.status = BinauralBetterEarStatus::low_target_energy;
        return false;
    }
    if (output.left_masker_mean_square < config.minimum_mean_square ||
        output.right_masker_mean_square < config.minimum_mean_square) {
        output.status = BinauralBetterEarStatus::low_masker_energy;
        return false;
    }

    constexpr double kTenOverLnTen = 4.3429448190325182765;
    output.left_snr_db = kTenOverLnTen *
        (std::log(output.left_target_mean_square) -
         std::log(output.left_masker_mean_square));
    output.right_snr_db = kTenOverLnTen *
        (std::log(output.right_target_mean_square) -
         std::log(output.right_masker_mean_square));
    if (!std::isfinite(output.left_snr_db) ||
        !std::isfinite(output.right_snr_db)) {
        output.status = BinauralBetterEarStatus::numerical_failure;
        return false;
    }

    // Treat sub-picodB differences as numerical ties so channel selection is
    // deterministic when the underlying per-ear ratios are mathematically equal.
    constexpr double kSelectionTieToleranceDb = 1.0e-12;
    if (output.right_snr_db >
        output.left_snr_db + kSelectionTieToleranceDb) {
        output.better_ear = BinauralBetterEarChannel::right;
        output.better_ear_snr_db = output.right_snr_db;
    } else {
        output.better_ear = BinauralBetterEarChannel::left;
        output.better_ear_snr_db = output.left_snr_db;
    }
    output.status = BinauralBetterEarStatus::valid;
    return true;
}

} // namespace dsp::psychoacoustic::research
