#include "psychoacoustic_temporal_masking_batch.h"
#include <cassert>
#include <cmath>

using namespace dsp::psychoacoustic::research;

int main() {
    TemporalMaskingBatchConfig config{};
    config.forward_kernel.term_count = 2u;
    config.forward_kernel.maximum_gap_seconds = 0.2;
    config.forward_kernel.terms[0] = {0.5, 0.01};
    config.forward_kernel.terms[1] = {0.25, 0.04};
    config.backward_kernel.term_count = 2u;
    config.backward_kernel.maximum_lead_seconds = 0.025;
    config.backward_kernel.terms[0] = {0.45, 0.003};
    config.backward_kernel.terms[1] = {0.25, 0.009};
    config.forward_accumulation.exponent = 1.0;
    config.backward_accumulation.exponent = 1.0;

    TemporalMaskingBatchInput input{};
    TemporalMaskingBatchResult result{};

    // Mixed batch exercises both temporal directions and explicit abstentions.
    input.pair_count = 5u;
    input.pairs[0] = {2.0, 0.04, {TemporalUncertaintyRelation::forward, 0.002, 0.008}};
    input.pairs[1] = {1.0, 0.02, {TemporalUncertaintyRelation::forward, 0.01, 0.02}};
    input.pairs[2] = {3.0, 0.03, {TemporalUncertaintyRelation::backward, 0.001, 0.006}};
    input.pairs[3] = {1.0, 0.01, {TemporalUncertaintyRelation::ambiguous, 0.0, 0.0}};
    input.pairs[4] = {1.0, 0.01, {TemporalUncertaintyRelation::simultaneous, 0.0, 0.0}};
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::partial_and_static);
    assert(result.forward_count == 2u && result.backward_count == 1u);
    assert(result.ambiguous_count == 1u && result.simultaneous_count == 1u);
    assert(!result.temporal_coverage_complete);
    assert(result.forward.status == ForwardMaskingAccumulationStatus::valid);
    assert(result.backward.status == BackwardMaskingAccumulationStatus::valid);
    assert(result.forward.minimum_accumulated_excess_power <=
           result.forward.maximum_accumulated_excess_power);
    assert(result.backward.minimum_accumulated_excess_power <=
           result.backward.maximum_accumulated_excess_power);

    // Outside-support pairs are explicitly accounted for as zero temporal contribution.
    input.pair_count = 1u;
    input.pairs[0] = {1.0, 0.01, {TemporalUncertaintyRelation::forward, 0.21, 0.25}};
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::valid);
    assert(result.outside_support_count == 1u && result.forward_count == 0u);
    assert(result.temporal_coverage_complete);

    // Ambiguity is not silently converted into a zero-valued contribution.
    input.pairs[0] = {1.0, 0.01, {TemporalUncertaintyRelation::ambiguous, 0.0, 0.0}};
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::partial_unresolved);
    assert(result.ambiguous_count == 1u && !result.temporal_coverage_complete);
    assert(result.forward.status == ForwardMaskingAccumulationStatus::invalid_input);

    // A simultaneous-only batch explicitly requests the static model path.
    input.pairs[0] = {1.0, 0.01, {TemporalUncertaintyRelation::simultaneous, 0.0, 0.0}};
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::requires_static_model);
    assert(result.simultaneous_count == 1u && !result.temporal_coverage_complete);
    assert(result.forward_count == 0u && result.backward_count == 0u);

    // Exact capacity: eight backward pairs fit without truncation.
    input.pair_count = kMaximumTemporalMaskingPairs;
    for (std::size_t i = 0; i < input.pair_count; ++i) {
        input.pairs[i] = {1.0 + static_cast<double>(i), 0.02,
            {TemporalUncertaintyRelation::backward, 0.001, 0.006}};
    }
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::valid);
    assert(result.backward_count == kMaximumTemporalMaskingPairs);
    assert(result.forward_count == 0u && result.temporal_coverage_complete);
    assert(result.backward.status == BackwardMaskingAccumulationStatus::valid);

    // Exact capacity: eight forward pairs also fit without truncation.
    for (std::size_t i = 0; i < input.pair_count; ++i) {
        input.pairs[i] = {1.0 + static_cast<double>(i), 0.02,
            {TemporalUncertaintyRelation::forward, 0.001, 0.006}};
    }
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::valid);
    assert(result.forward_count == kMaximumTemporalMaskingPairs);
    assert(result.backward_count == 0u && result.temporal_coverage_complete);
    assert(result.forward.status == ForwardMaskingAccumulationStatus::valid);

    // A late invalid pair must not leak a partially accumulated result.
    input.pair_count = 2u;
    input.pairs[0] = {1.0, 0.02, {TemporalUncertaintyRelation::forward, 0.002, 0.008}};
    input.pairs[1] = {-1.0, 0.02, {TemporalUncertaintyRelation::forward, 0.002, 0.008}};
    assert(!evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::invalid_input);
    assert(result.forward_count == 0u && result.backward_count == 0u);
    assert(result.outside_support_count == 0u && result.ambiguous_count == 0u);
    assert(result.simultaneous_count == 0u && !result.temporal_coverage_complete);
    assert(result.forward.status == ForwardMaskingAccumulationStatus::invalid_input);
    assert(result.backward.status == BackwardMaskingAccumulationStatus::invalid_input);

    input.pair_count = 0u;
    assert(!evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::invalid_input);
    input.pair_count = kMaximumTemporalMaskingPairs + 1u;
    assert(!evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::invalid_input);
    return 0;
}
