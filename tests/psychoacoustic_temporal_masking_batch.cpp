#include "psychoacoustic_temporal_masking_batch.h"
namespace dsp::psychoacoustic::research {
bool evaluate_temporal_masking_batch(
    const TemporalMaskingBatchInput& input,
    const TemporalMaskingBatchConfig& config,
    TemporalMaskingBatchResult& output) noexcept {
    output = TemporalMaskingBatchResult{};
    if (input.pair_count == 0u || input.pair_count > kMaximumTemporalMaskingPairs) {
        output.status = TemporalMaskingBatchStatus::invalid_input;
        return false;
    }
    ForwardMaskingAccumulationBoundsInput forward_input{};
    BackwardMaskingAccumulationBoundsInput backward_input{};
    for (std::size_t i = 0; i < input.pair_count; ++i) {
        TemporalMaskingEvaluation pair{};
        if (!evaluate_temporal_masking(input.pairs[i].masker_power,
                input.pairs[i].masker_duration_seconds, input.pairs[i].timing,
                config.forward_kernel, config.backward_kernel, pair)) {
            output.status = pair.status == TemporalMaskingDispatchStatus::invalid_input
                ? TemporalMaskingBatchStatus::invalid_input
                : TemporalMaskingBatchStatus::numerical_failure;
            return false;
        }
        switch (pair.status) {
        case TemporalMaskingDispatchStatus::forward_estimate:
            if (forward_input.contribution_count >= kMaximumForwardMaskers) {
                output.status = TemporalMaskingBatchStatus::invalid_input;
                return false;
            }
            forward_input.contributions[forward_input.contribution_count++] = {
                pair.forward.minimum_excess_masking_power,
                pair.forward.maximum_excess_masking_power};
            ++output.forward_count;
            break;
        case TemporalMaskingDispatchStatus::backward_estimate:
            if (backward_input.contribution_count >= kMaximumBackwardMaskers) {
                output.status = TemporalMaskingBatchStatus::invalid_input;
                return false;
            }
            backward_input.contributions[backward_input.contribution_count++] = {
                pair.backward.minimum_excess_masking_power,
                pair.backward.maximum_excess_masking_power};
            ++output.backward_count;
            break;
        case TemporalMaskingDispatchStatus::outside_support:
            ++output.outside_support_count;
            break;
        case TemporalMaskingDispatchStatus::ambiguous_timing:
            ++output.ambiguous_count;
            break;
        case TemporalMaskingDispatchStatus::simultaneous_requires_static_model:
            ++output.simultaneous_count;
            break;
        case TemporalMaskingDispatchStatus::invalid_input:
            output.status = TemporalMaskingBatchStatus::invalid_input;
            return false;
        case TemporalMaskingDispatchStatus::numerical_failure:
        default:
            output.status = TemporalMaskingBatchStatus::numerical_failure;
            return false;
        }
    }
    if (forward_input.contribution_count > 0u &&
        !accumulate_forward_masker_bounds(forward_input, config.forward_accumulation,
                                           output.forward)) {
        output.status = output.forward.status == ForwardMaskingAccumulationStatus::invalid_input
            ? TemporalMaskingBatchStatus::invalid_input
            : TemporalMaskingBatchStatus::numerical_failure;
        return false;
    }
    if (backward_input.contribution_count > 0u &&
        !accumulate_backward_masker_bounds(backward_input, config.backward_accumulation,
                                            output.backward)) {
        output.status = output.backward.status == BackwardMaskingAccumulationStatus::invalid_input
            ? TemporalMaskingBatchStatus::invalid_input
            : TemporalMaskingBatchStatus::numerical_failure;
        return false;
    }
    output.temporal_coverage_complete =
        output.ambiguous_count == 0u && output.simultaneous_count == 0u;
    if (output.ambiguous_count > 0u && output.simultaneous_count > 0u)
        output.status = TemporalMaskingBatchStatus::partial_and_static;
    else if (output.ambiguous_count > 0u)
        output.status = TemporalMaskingBatchStatus::partial_unresolved;
    else if (output.simultaneous_count > 0u)
        output.status = TemporalMaskingBatchStatus::requires_static_model;
    else
        output.status = TemporalMaskingBatchStatus::valid;
    return true;
}
}
