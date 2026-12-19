#include "psychoacoustic_temporal_masking_evaluator.h"
#include <cmath>
namespace dsp::psychoacoustic::research {
bool evaluate_temporal_masking(
    double masker_power,
    double masker_duration_seconds,
    const TemporalUncertaintyResult& timing,
    const ForwardMaskingConfig& forward_config,
    const BackwardMaskingConfig& backward_config,
    TemporalMaskingEvaluation& output) noexcept {
    output = TemporalMaskingEvaluation{};
    if (!std::isfinite(masker_power) || masker_power < 0.0 ||
        !std::isfinite(masker_duration_seconds) || masker_duration_seconds < 0.0 ||
        !std::isfinite(timing.minimum_gap_seconds) ||
        !std::isfinite(timing.maximum_gap_seconds) ||
        timing.minimum_gap_seconds < 0.0 ||
        timing.maximum_gap_seconds < timing.minimum_gap_seconds) {
        output.status = TemporalMaskingDispatchStatus::invalid_input;
        return false;
    }
    switch (timing.relation) {
    case TemporalUncertaintyRelation::forward: {
        if (!estimate_forward_masking_bounds(masker_power, masker_duration_seconds,
                                               timing, forward_config, output.forward)) {
            output.status = output.forward.status == ForwardMaskingBoundsStatus::invalid_input
                ? TemporalMaskingDispatchStatus::invalid_input
                : TemporalMaskingDispatchStatus::numerical_failure;
            return false;
        }
        if (output.forward.status == ForwardMaskingBoundsStatus::valid)
            output.status = TemporalMaskingDispatchStatus::forward_estimate;
        else if (output.forward.status == ForwardMaskingBoundsStatus::outside_support)
            output.status = TemporalMaskingDispatchStatus::outside_support;
        else if (output.forward.status == ForwardMaskingBoundsStatus::ambiguous_timing)
            output.status = TemporalMaskingDispatchStatus::ambiguous_timing;
        else if (output.forward.status == ForwardMaskingBoundsStatus::invalid_input)
            output.status = TemporalMaskingDispatchStatus::invalid_input;
        else
            output.status = TemporalMaskingDispatchStatus::numerical_failure;
        return output.status != TemporalMaskingDispatchStatus::invalid_input &&
               output.status != TemporalMaskingDispatchStatus::numerical_failure;
    }
    case TemporalUncertaintyRelation::backward: {
        if (!estimate_backward_masking_bounds(masker_power, timing,
                                               backward_config, output.backward)) {
            output.status = output.backward.status == BackwardMaskingBoundsStatus::invalid_input
                ? TemporalMaskingDispatchStatus::invalid_input
                : TemporalMaskingDispatchStatus::numerical_failure;
            return false;
        }
        if (output.backward.status == BackwardMaskingBoundsStatus::valid)
            output.status = TemporalMaskingDispatchStatus::backward_estimate;
        else if (output.backward.status == BackwardMaskingBoundsStatus::outside_support)
            output.status = TemporalMaskingDispatchStatus::outside_support;
        else if (output.backward.status == BackwardMaskingBoundsStatus::ambiguous_timing)
            output.status = TemporalMaskingDispatchStatus::ambiguous_timing;
        else if (output.backward.status == BackwardMaskingBoundsStatus::invalid_input)
            output.status = TemporalMaskingDispatchStatus::invalid_input;
        else
            output.status = TemporalMaskingDispatchStatus::numerical_failure;
        return output.status != TemporalMaskingDispatchStatus::invalid_input &&
               output.status != TemporalMaskingDispatchStatus::numerical_failure;
    }
    case TemporalUncertaintyRelation::simultaneous:
        output.status = TemporalMaskingDispatchStatus::simultaneous_requires_static_model;
        return true;
    case TemporalUncertaintyRelation::ambiguous:
        output.status = TemporalMaskingDispatchStatus::ambiguous_timing;
        return true;
    case TemporalUncertaintyRelation::invalid_input:
    default:
        output.status = TemporalMaskingDispatchStatus::invalid_input;
        return false;
    }
}
}
