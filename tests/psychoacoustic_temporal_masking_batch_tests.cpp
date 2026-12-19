#include "psychoacoustic_temporal_masking_batch.h"
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <limits>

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

    // Classification and per-direction aggregation must be independent of
    // input order, including when forward, backward, outside-support,
    // ambiguous, and simultaneous pairs are interleaved.
    TemporalMaskingBatchInput mixed_permutation{};
    mixed_permutation.pair_count = 5u;
    mixed_permutation.pairs[0] = {2.0, 0.04,
        {TemporalUncertaintyRelation::forward, 0.002, 0.008}};
    mixed_permutation.pairs[1] = {3.0, 0.03,
        {TemporalUncertaintyRelation::backward, 0.001, 0.006}};
    mixed_permutation.pairs[2] = {1.0, 0.01,
        {TemporalUncertaintyRelation::forward, 0.21, 0.25}};
    mixed_permutation.pairs[3] = {1.0, 0.01,
        {TemporalUncertaintyRelation::ambiguous, 0.0, 0.0}};
    mixed_permutation.pairs[4] = {1.0, 0.01,
        {TemporalUncertaintyRelation::simultaneous, 0.0, 0.0}};
    TemporalMaskingBatchResult mixed_reference{};
    assert(evaluate_temporal_masking_batch(
        mixed_permutation, config, mixed_reference));
    const auto same_value = [](double a, double b) {
        const double scale = 1.0 + (std::fabs(a) > std::fabs(b)
            ? std::fabs(a) : std::fabs(b));
        return std::fabs(a - b) <= 1.0e-12 * scale;
    };
    std::array<std::size_t, 5> permutation{{0u, 1u, 2u, 3u, 4u}};
    do {
        TemporalMaskingBatchInput permuted{};
        permuted.pair_count = permutation.size();
        for (std::size_t i = 0; i < permutation.size(); ++i) {
            permuted.pairs[i] = mixed_permutation.pairs[permutation[i]];
        }
        TemporalMaskingBatchResult candidate{};
        assert(evaluate_temporal_masking_batch(permuted, config, candidate));
        assert(candidate.status == mixed_reference.status);
        assert(candidate.forward_count == mixed_reference.forward_count);
        assert(candidate.backward_count == mixed_reference.backward_count);
        assert(candidate.outside_support_count == mixed_reference.outside_support_count);
        assert(candidate.ambiguous_count == mixed_reference.ambiguous_count);
        assert(candidate.simultaneous_count == mixed_reference.simultaneous_count);
        assert(candidate.temporal_coverage_complete ==
               mixed_reference.temporal_coverage_complete);
        assert(same_value(candidate.forward.minimum_accumulated_excess_power,
                          mixed_reference.forward.minimum_accumulated_excess_power));
        assert(same_value(candidate.forward.maximum_accumulated_excess_power,
                          mixed_reference.forward.maximum_accumulated_excess_power));
        assert(same_value(candidate.backward.minimum_accumulated_excess_power,
                          mixed_reference.backward.minimum_accumulated_excess_power));
        assert(same_value(candidate.backward.maximum_accumulated_excess_power,
                          mixed_reference.backward.maximum_accumulated_excess_power));
    } while (std::next_permutation(permutation.begin(), permutation.end()));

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

    // End-to-end permutation invariance for both candidate accumulation orders.
    // Inputs deliberately span different magnitudes and timing gaps; comparisons
    // allow small floating-point summation differences, not arbitrary drift.
    const auto close_enough = [](double a, double b) {
        const double scale = 1.0 + (std::fabs(a) > std::fabs(b) ? std::fabs(a) : std::fabs(b));
        return std::fabs(a - b) <= 1.0e-12 * scale;
    };
    TemporalMaskingBatchInput ordered{};
    TemporalMaskingBatchInput reversed{};
    ordered.pair_count = kMaximumTemporalMaskingPairs;
    reversed.pair_count = kMaximumTemporalMaskingPairs;
    for (std::size_t i = 0; i < ordered.pair_count; ++i) {
        const double power = 0.25 + static_cast<double>((i + 1u) * (i + 2u));
        const double gap_min = 0.001 * static_cast<double>(i + 1u);
        const double gap_max = gap_min + 0.002;
        ordered.pairs[i] = {power, 0.015,
            {TemporalUncertaintyRelation::forward, gap_min, gap_max}};
    }
    for (std::size_t i = 0; i < ordered.pair_count; ++i) {
        reversed.pairs[i] = ordered.pairs[ordered.pair_count - 1u - i];
    }

    config.forward_accumulation.reference_power = 1.7;
    config.forward_accumulation.exponent = 0.63;
    config.forward_accumulation.order = ForwardMaskingAccumulationOrder::sum_then_compress;
    TemporalMaskingBatchResult forward_sum_ordered{}, forward_sum_reversed{};
    assert(evaluate_temporal_masking_batch(ordered, config, forward_sum_ordered));
    assert(evaluate_temporal_masking_batch(reversed, config, forward_sum_reversed));
    assert(forward_sum_ordered.forward_count == forward_sum_reversed.forward_count);
    assert(close_enough(forward_sum_ordered.forward.minimum_accumulated_excess_power,
                        forward_sum_reversed.forward.minimum_accumulated_excess_power));
    assert(close_enough(forward_sum_ordered.forward.maximum_accumulated_excess_power,
                        forward_sum_reversed.forward.maximum_accumulated_excess_power));

    config.forward_accumulation.order = ForwardMaskingAccumulationOrder::compress_then_sum;
    TemporalMaskingBatchResult forward_compress_ordered{}, forward_compress_reversed{};
    assert(evaluate_temporal_masking_batch(ordered, config, forward_compress_ordered));
    assert(evaluate_temporal_masking_batch(reversed, config, forward_compress_reversed));
    assert(close_enough(forward_compress_ordered.forward.minimum_accumulated_excess_power,
                        forward_compress_reversed.forward.minimum_accumulated_excess_power));
    assert(close_enough(forward_compress_ordered.forward.maximum_accumulated_excess_power,
                        forward_compress_reversed.forward.maximum_accumulated_excess_power));
    assert(!close_enough(forward_sum_ordered.forward.maximum_accumulated_excess_power,
                         forward_compress_ordered.forward.maximum_accumulated_excess_power));

    for (std::size_t i = 0; i < ordered.pair_count; ++i) {
        const double power = 0.5 + static_cast<double>((i + 1u) * (i + 1u));
        const double gap_min = 0.0005 * static_cast<double>(i + 1u);
        const double gap_max = gap_min + 0.001;
        ordered.pairs[i] = {power, 0.012,
            {TemporalUncertaintyRelation::backward, gap_min, gap_max}};
    }
    for (std::size_t i = 0; i < ordered.pair_count; ++i) {
        reversed.pairs[i] = ordered.pairs[ordered.pair_count - 1u - i];
    }
    config.backward_accumulation.reference_power = 1.3;
    config.backward_accumulation.exponent = 0.71;
    config.backward_accumulation.order = BackwardMaskingAccumulationOrder::sum_then_compress;
    TemporalMaskingBatchResult backward_sum_ordered{}, backward_sum_reversed{};
    assert(evaluate_temporal_masking_batch(ordered, config, backward_sum_ordered));
    assert(evaluate_temporal_masking_batch(reversed, config, backward_sum_reversed));
    assert(close_enough(backward_sum_ordered.backward.minimum_accumulated_excess_power,
                        backward_sum_reversed.backward.minimum_accumulated_excess_power));
    assert(close_enough(backward_sum_ordered.backward.maximum_accumulated_excess_power,
                        backward_sum_reversed.backward.maximum_accumulated_excess_power));

    config.backward_accumulation.order = BackwardMaskingAccumulationOrder::compress_then_sum;
    TemporalMaskingBatchResult backward_compress_ordered{}, backward_compress_reversed{};
    assert(evaluate_temporal_masking_batch(ordered, config, backward_compress_ordered));
    assert(evaluate_temporal_masking_batch(reversed, config, backward_compress_reversed));
    assert(close_enough(backward_compress_ordered.backward.minimum_accumulated_excess_power,
                        backward_compress_reversed.backward.minimum_accumulated_excess_power));
    assert(close_enough(backward_compress_ordered.backward.maximum_accumulated_excess_power,
                        backward_compress_reversed.backward.maximum_accumulated_excess_power));
    assert(!close_enough(backward_sum_ordered.backward.maximum_accumulated_excess_power,
                         backward_compress_ordered.backward.maximum_accumulated_excess_power));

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

    // Subnormal positive power remains a valid input; underflow of its
    // contribution to zero is representable and must not create NaNs.
    // Restore identity compression after the preceding permutation tests.
    // A sublinear exponent intentionally expands tiny inputs.
    config.forward_accumulation.exponent = 1.0;
    input.pair_count = 1u;
    input.pairs[0] = {std::numeric_limits<double>::denorm_min(), 0.01,
        {TemporalUncertaintyRelation::forward, 0.001, 0.002}};
    config.forward_kernel.duration_sensitivity = 0.0;
    config.forward_kernel.level_recovery_sensitivity = 0.0;
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::valid);
    assert(result.forward.minimum_accumulated_excess_power >= 0.0);
    assert(result.forward.maximum_accumulated_excess_power <=
           std::numeric_limits<double>::denorm_min());

    // A large but individually representable contribution is valid.
    input.pairs[0] = {1.0e307, 0.01,
        {TemporalUncertaintyRelation::forward, 0.001, 0.002}};
    assert(evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::valid);
    assert(std::isfinite(result.forward.maximum_accumulated_excess_power));

    // Eight large finite contributions overflow only at aggregation. The
    // batch must fail transactionally rather than expose a valid prefix.
    input.pair_count = kMaximumTemporalMaskingPairs;
    for (std::size_t i = 0; i < input.pair_count; ++i) {
        input.pairs[i] = {1.0e308, 0.01,
            {TemporalUncertaintyRelation::forward, 0.001, 0.002}};
    }
    assert(!evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::numerical_failure);
    assert(result.forward_count == 0u && result.backward_count == 0u);
    assert(result.forward.minimum_accumulated_excess_power == 0.0);
    assert(result.forward.maximum_accumulated_excess_power == 0.0);

    // Malformed kernel parameters are rejected even if the input pair would
    // otherwise be outside support.
    config.forward_kernel.terms[0].time_constant_seconds = 0.0;
    input.pair_count = 1u;
    input.pairs[0] = {1.0, 0.01,
        {TemporalUncertaintyRelation::forward, 0.21, 0.25}};
    assert(!evaluate_temporal_masking_batch(input, config, result));
    assert(result.status == TemporalMaskingBatchStatus::invalid_input);
    assert(result.forward_count == 0u && result.backward_count == 0u);
    return 0;
}
