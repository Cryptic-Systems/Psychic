#include "psychoacoustic_temporal_masking_batch.h"

namespace dsp::psychoacoustic::research {
namespace {

bool fail_batch(TemporalMaskingBatchResult& output,
                TemporalMaskingBatchStatus status) noexcept {
    output = TemporalMaskingBatchResult{};
    output.status = status;
    return false;
}

} // namespace

bool evaluate_temporal_masking_batch(
    const TemporalMaskingBatchInput& input,
    const TemporalMaskingBatchConfig& config,
    TemporalMaskingBatchResult& output) noexcept {
    output = TemporalMaskingBatchResult{};
    if (input.pair_count == 0u ||
        input.pair_count > kMaximumTemporalMaskingPairs) {
        return fail_batch(output, TemporalMaskingBatchStatus::invalid_input);
    }

    TemporalMaskingBatchResult candidate{};
    ForwardMaskingAccumulationBoundsInput forward_input{};
    BackwardMaskingAccumulationBoundsInput backward_input{};

    for (std::size_t i = 0; i < input.pair_count; ++i) {
        TemporalMaskingEvaluation pair{};
        if (!evaluate_temporal_masking(
                input.pairs[i].masker_power,
                input.pairs[i].masker_duration_seconds,
                input.pairs[i].timing,
                config.forward_kernel,
                config.backward_kernel,
                pair)) {
            const auto status =
                pair.status == TemporalMaskingDispatchStatus::invalid_input
                    ? TemporalMaskingBatchStatus::invalid_input
                    : TemporalMaskingBatchStatus::numerical_failure;
            return fail_batch(output, status);
        }

        switch (pair.status) {
        case TemporalMaskingDispatchStatus::forward_estimate:
            if (forward_input.contribution_count >= kMaximumForwardMaskers) {
                return fail_batch(output, TemporalMaskingBatchStatus::invalid_input);
            }
            forward_input.contributions[forward_input.contribution_count++] = {
                pair.forward.minimum_excess_masking_power,
                pair.forward.maximum_excess_masking_power};
            ++candidate.forward_count;
            break;

        case TemporalMaskingDispatchStatus::backward_estimate:
            if (backward_input.contribution_count >= kMaximumBackwardMaskers) {
                return fail_batch(output, TemporalMaskingBatchStatus::invalid_input);
            }
            backward_input.contributions[backward_input.contribution_count++] = {
                pair.backward.minimum_excess_masking_power,
                pair.backward.maximum_excess_masking_power};
            ++candidate.backward_count;
            break;

        case TemporalMaskingDispatchStatus::outside_support:
            ++candidate.outside_support_count;
            break;

        case TemporalMaskingDispatchStatus::ambiguous_timing:
            ++candidate.ambiguous_count;
            break;

        case TemporalMaskingDispatchStatus::simultaneous_requires_static_model:
            ++candidate.simultaneous_count;
            break;

        case TemporalMaskingDispatchStatus::invalid_input:
            return fail_batch(output, TemporalMaskingBatchStatus::invalid_input);

        case TemporalMaskingDispatchStatus::numerical_failure:
        default:
            return fail_batch(output, TemporalMaskingBatchStatus::numerical_failure);
        }
    }

    if (forward_input.contribution_count > 0u &&
        !accumulate_forward_masker_bounds(
            forward_input, config.forward_accumulation, candidate.forward)) {
        const auto status =
            candidate.forward.status == ForwardMaskingAccumulationStatus::invalid_input
                ? TemporalMaskingBatchStatus::invalid_input
                : TemporalMaskingBatchStatus::numerical_failure;
        return fail_batch(output, status);
    }

    if (backward_input.contribution_count > 0u &&
        !accumulate_backward_masker_bounds(
            backward_input, config.backward_accumulation, candidate.backward)) {
        const auto status =
            candidate.backward.status == BackwardMaskingAccumulationStatus::invalid_input
                ? TemporalMaskingBatchStatus::invalid_input
                : TemporalMaskingBatchStatus::numerical_failure;
        return fail_batch(output, status);
    }

    candidate.temporal_coverage_complete =
        candidate.ambiguous_count == 0u && candidate.simultaneous_count == 0u;

    if (candidate.ambiguous_count > 0u && candidate.simultaneous_count > 0u) {
        candidate.status = TemporalMaskingBatchStatus::partial_and_static;
    } else if (candidate.ambiguous_count > 0u) {
        candidate.status = TemporalMaskingBatchStatus::partial_unresolved;
    } else if (candidate.simultaneous_count > 0u) {
        candidate.status = TemporalMaskingBatchStatus::requires_static_model;
    } else {
        candidate.status = TemporalMaskingBatchStatus::valid;
    }

    output = candidate;
    return true;
}

} // namespace dsp::psychoacoustic::research
