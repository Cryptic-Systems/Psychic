#include "psychoacoustic_forward_masking_bounds.h"
#include <cmath>
namespace dsp::psychoacoustic::research {
bool estimate_forward_masking_bounds(
    double masker_power,
    double masker_duration_seconds,
    const TemporalUncertaintyResult& timing,
    const ForwardMaskingConfig& config,
    ForwardMaskingBounds& output) noexcept {
    output = ForwardMaskingBounds{};
    if (timing.relation == TemporalUncertaintyRelation::ambiguous) {
        output.status = ForwardMaskingBoundsStatus::ambiguous_timing;
        return true;
    }
    if (timing.relation != TemporalUncertaintyRelation::forward) {
        output.status = timing.relation == TemporalUncertaintyRelation::invalid_input
            ? ForwardMaskingBoundsStatus::invalid_input
            : ForwardMaskingBoundsStatus::wrong_temporal_relation;
        return timing.relation != TemporalUncertaintyRelation::invalid_input;
    }
    if (!std::isfinite(timing.minimum_gap_seconds) ||
        !std::isfinite(timing.maximum_gap_seconds) ||
        timing.minimum_gap_seconds < 0.0 ||
        timing.maximum_gap_seconds < timing.minimum_gap_seconds ||
        !std::isfinite(masker_power) || masker_power < 0.0 ||
        !std::isfinite(masker_duration_seconds) || masker_duration_seconds < 0.0) {
        output.status = ForwardMaskingBoundsStatus::invalid_input;
        return false;
    }
    if (timing.minimum_gap_seconds > config.maximum_gap_seconds) {
        output.status = ForwardMaskingBoundsStatus::outside_support;
        return true;
    }
    ForwardMaskingEstimate upper{};
    const ForwardMaskingInput earliest{masker_power, timing.minimum_gap_seconds,
                                       masker_duration_seconds};
    if (!estimate_forward_masking(earliest, config, upper)) {
        output.status = upper.status == ForwardMaskingStatus::invalid_input
            ? ForwardMaskingBoundsStatus::invalid_input
            : ForwardMaskingBoundsStatus::numerical_failure;
        return false;
    }
    if (upper.status != ForwardMaskingStatus::valid) {
        output.status = upper.status == ForwardMaskingStatus::outside_support
            ? ForwardMaskingBoundsStatus::outside_support
            : ForwardMaskingBoundsStatus::numerical_failure;
        return upper.status == ForwardMaskingStatus::outside_support;
    }
    output.maximum_kernel_value = upper.normalized_kernel_value;
    output.maximum_excess_masking_power = upper.excess_masking_power;
    if (timing.maximum_gap_seconds > config.maximum_gap_seconds) {
        output.minimum_kernel_value = 0.0;
        output.minimum_excess_masking_power = 0.0;
    } else {
        ForwardMaskingEstimate lower{};
        const ForwardMaskingInput latest{masker_power, timing.maximum_gap_seconds,
                                         masker_duration_seconds};
        if (!estimate_forward_masking(latest, config, lower) ||
            lower.status != ForwardMaskingStatus::valid) {
            output.status = ForwardMaskingBoundsStatus::numerical_failure;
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
        output = ForwardMaskingBounds{};
        output.status = ForwardMaskingBoundsStatus::numerical_failure;
        return false;
    }
    output.status = ForwardMaskingBoundsStatus::valid;
    return true;
}
}
