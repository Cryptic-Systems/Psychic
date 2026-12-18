#include "psychoacoustic_backward_masking_bounds.h"
#include <cmath>
namespace dsp::psychoacoustic::research {
bool estimate_backward_masking_bounds(
    double masker_power,
    const TemporalUncertaintyResult& timing,
    const BackwardMaskingConfig& config,
    BackwardMaskingBounds& output) noexcept {
    output = BackwardMaskingBounds{};
    if (timing.relation == TemporalUncertaintyRelation::ambiguous) {
        output.status = BackwardMaskingBoundsStatus::ambiguous_timing;
        return true;
    }
    if (timing.relation != TemporalUncertaintyRelation::backward) {
        output.status = timing.relation == TemporalUncertaintyRelation::invalid_input
            ? BackwardMaskingBoundsStatus::invalid_input
            : BackwardMaskingBoundsStatus::wrong_temporal_relation;
        return timing.relation != TemporalUncertaintyRelation::invalid_input;
    }
    if (!std::isfinite(timing.minimum_gap_seconds) ||
        !std::isfinite(timing.maximum_gap_seconds) ||
        timing.minimum_gap_seconds < 0.0 ||
        timing.maximum_gap_seconds < timing.minimum_gap_seconds ||
        !std::isfinite(masker_power) || masker_power < 0.0 ||
        !std::isfinite(config.maximum_lead_seconds) ||
        config.maximum_lead_seconds <= 0.0) {
        output.status = BackwardMaskingBoundsStatus::invalid_input;
        return false;
    }
    if (timing.minimum_gap_seconds > config.maximum_lead_seconds) {
        output.status = BackwardMaskingBoundsStatus::outside_support;
        return true;
    }
    BackwardMaskingEstimate upper{};
    if (!estimate_backward_masking(
            BackwardMaskingInput{masker_power, timing.minimum_gap_seconds},
            config, upper)) {
        output.status = upper.status == BackwardMaskingStatus::invalid_input
            ? BackwardMaskingBoundsStatus::invalid_input
            : BackwardMaskingBoundsStatus::numerical_failure;
        return false;
    }
    if (upper.status != BackwardMaskingStatus::valid) {
        output.status = upper.status == BackwardMaskingStatus::outside_support
            ? BackwardMaskingBoundsStatus::outside_support
            : BackwardMaskingBoundsStatus::numerical_failure;
        return upper.status == BackwardMaskingStatus::outside_support;
    }
    output.maximum_kernel_value = upper.normalized_kernel_value;
    output.maximum_excess_masking_power = upper.excess_masking_power;
    if (timing.maximum_gap_seconds > config.maximum_lead_seconds) {
        output.minimum_kernel_value = 0.0;
        output.minimum_excess_masking_power = 0.0;
    } else {
        BackwardMaskingEstimate lower{};
        if (!estimate_backward_masking(
                BackwardMaskingInput{masker_power, timing.maximum_gap_seconds},
                config, lower) ||
            lower.status != BackwardMaskingStatus::valid) {
            output.status = BackwardMaskingBoundsStatus::numerical_failure;
            return false;
        }
        output.minimum_kernel_value = lower.normalized_kernel_value;
        output.minimum_excess_masking_power = lower.excess_masking_power;
    }
    if (!std::isfinite(output.minimum_kernel_value) ||
        !std::isfinite(output.maximum_kernel_value) ||
        !std::isfinite(output.minimum_excess_masking_power) ||
        !std::isfinite(output.maximum_excess_masking_power) ||
        output.minimum_kernel_value < 0.0 ||
        output.minimum_kernel_value > output.maximum_kernel_value ||
        output.minimum_excess_masking_power < 0.0 ||
        output.minimum_excess_masking_power > output.maximum_excess_masking_power) {
        output = BackwardMaskingBounds{};
        output.status = BackwardMaskingBoundsStatus::numerical_failure;
        return false;
    }
    output.status = BackwardMaskingBoundsStatus::valid;
    return true;
}
}
