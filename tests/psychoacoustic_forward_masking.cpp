#include "psychoacoustic_forward_masking.h"

#include <cmath>

namespace dsp::psychoacoustic::research {

bool estimate_forward_masking(
    const ForwardMaskingInput& input,
    const ForwardMaskingConfig& config,
    ForwardMaskingEstimate& output) noexcept {
    output = ForwardMaskingEstimate{};

    if (!std::isfinite(input.masker_power) || input.masker_power < 0.0 ||
        !std::isfinite(input.masker_to_probe_gap_seconds) ||
        input.masker_to_probe_gap_seconds < 0.0 ||
        !std::isfinite(input.masker_duration_seconds) ||
        input.masker_duration_seconds < 0.0 ||
        config.term_count == 0u ||
        config.term_count > kMaximumForwardMaskingTerms ||
        !std::isfinite(config.maximum_gap_seconds) ||
        config.maximum_gap_seconds <= 0.0 ||
        !std::isfinite(config.duration_sensitivity) ||
        config.duration_sensitivity < 0.0 || config.duration_sensitivity > 1.0 ||
        !std::isfinite(config.duration_time_constant_seconds) ||
        config.duration_time_constant_seconds <= 0.0 ||
        !std::isfinite(config.level_recovery_sensitivity) ||
        config.level_recovery_sensitivity < 0.0 ||
        config.level_recovery_sensitivity > 1.0 ||
        !std::isfinite(config.level_reference_power) ||
        config.level_reference_power <= 0.0) {
        output.status = ForwardMaskingStatus::invalid_input;
        return false;
    }

    double weight_sum = 0.0;
    for (std::size_t i = 0; i < config.term_count; ++i) {
        const ForwardMaskingTerm& term = config.terms[i];
        if (!std::isfinite(term.weight) || term.weight < 0.0 ||
            !std::isfinite(term.time_constant_seconds) ||
            term.time_constant_seconds <= 0.0) {
            output.status = ForwardMaskingStatus::invalid_input;
            return false;
        }
        weight_sum += term.weight;
        if (!std::isfinite(weight_sum) || weight_sum > 1.0) {
            output.status = ForwardMaskingStatus::invalid_input;
            return false;
        }
    }

    if (input.masker_to_probe_gap_seconds > config.maximum_gap_seconds) {
        output.status = ForwardMaskingStatus::outside_support;
        return true;
    }

    double level_log_ratio = 0.0;
    if (input.masker_power > 0.0) {
        level_log_ratio = std::log(input.masker_power) -
                          std::log(config.level_reference_power);
    }
    const double level_excess = level_log_ratio > 0.0 ? level_log_ratio : 0.0;
    const double recovery_scale =
        1.0 + config.level_recovery_sensitivity * level_excess;

    double kernel = 0.0;
    for (std::size_t i = 0; i < config.term_count; ++i) {
        const ForwardMaskingTerm& term = config.terms[i];
        kernel += term.weight * std::exp(
            -input.masker_to_probe_gap_seconds /
            (term.time_constant_seconds * recovery_scale));
    }
    const double duration_fraction = 1.0 - std::exp(
        -input.masker_duration_seconds / config.duration_time_constant_seconds);
    const double duration_gain = (1.0 - config.duration_sensitivity) +
        config.duration_sensitivity * duration_fraction;
    kernel *= duration_gain;
    const double contribution = input.masker_power * kernel;
    if (!std::isfinite(recovery_scale) || recovery_scale < 1.0 ||
        !std::isfinite(kernel) || !std::isfinite(contribution) ||
        kernel < 0.0 || kernel > 1.0 || contribution < 0.0) {
        output.status = ForwardMaskingStatus::numerical_failure;
        return false;
    }

    output.status = ForwardMaskingStatus::valid;
    output.normalized_kernel_value = kernel;
    output.excess_masking_power = contribution;
    return true;
}

} // namespace dsp::psychoacoustic::research
