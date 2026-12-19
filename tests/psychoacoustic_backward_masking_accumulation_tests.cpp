#include "psychoacoustic_backward_masking.h"
#include "psychoacoustic_backward_masking_accumulation.h"
#include "psychoacoustic_backward_masking_bounds.h"

#include <cassert>
#include <cmath>
#include <limits>
#include <initializer_list>

using namespace dsp::psychoacoustic::research;

namespace {

double oracle_compress(double value, double reference, double exponent) {
    return value == 0.0 ? 0.0 :
        reference * std::pow(value / reference, exponent);
}

double oracle_sum_then_compress(const double* values, std::size_t count,
                                double reference, double exponent) {
    double sum = 0.0;
    for (std::size_t i = 0; i < count; ++i) sum += values[i];
    return oracle_compress(sum, reference, exponent);
}

double oracle_compress_then_sum(const double* values, std::size_t count,
                                double reference, double exponent) {
    double sum = 0.0;
    for (std::size_t i = 0; i < count; ++i)
        sum += oracle_compress(values[i], reference, exponent);
    return sum;
}

} // namespace

int main() {
    BackwardMaskingConfig temporal{};
    temporal.term_count = 2u;
    temporal.maximum_lead_seconds = 0.02;
    temporal.terms[0] = BackwardMaskingTerm{0.5, 0.002};
    temporal.terms[1] = BackwardMaskingTerm{0.2, 0.008};

    const BackwardMaskingInput maskers[] = {
        {2.0, 0.001}, {1.5, 0.004}, {0.75, 0.012}, {4.0, 0.021}
    };
    double contributions[4]{};
    std::size_t active_count = 0u;
    for (const auto& masker : maskers) {
        BackwardMaskingEstimate estimate{};
        assert(estimate_backward_masking(masker, temporal, estimate));
        if (estimate.status == BackwardMaskingStatus::valid)
            contributions[active_count++] = estimate.excess_masking_power;
        else
            assert(estimate.status == BackwardMaskingStatus::outside_support);
    }
    assert(active_count == 3u);

    BackwardMaskingAccumulationInput input{};
    input.contribution_count = active_count;
    for (std::size_t i = 0; i < active_count; ++i)
        input.contributions[i] = contributions[i];

    const double reference = 1.25;
    const double exponent = 0.65;
    BackwardMaskingAccumulationEstimate result{};
    BackwardMaskingAccumulationConfig config{
        BackwardMaskingAccumulationOrder::sum_then_compress,
        reference, exponent};
    assert(accumulate_backward_maskers(input, config, result));
    assert(result.status == BackwardMaskingAccumulationStatus::valid);
    const double oracle_a = oracle_sum_then_compress(
        contributions, active_count, reference, exponent);
    assert(std::abs(result.accumulated_excess_power - oracle_a) < 1.0e-12);

    config.order = BackwardMaskingAccumulationOrder::compress_then_sum;
    assert(accumulate_backward_maskers(input, config, result));
    const double oracle_b = oracle_compress_then_sum(
        contributions, active_count, reference, exponent);
    assert(std::abs(result.accumulated_excess_power - oracle_b) < 1.0e-12);
    assert(std::abs(oracle_a - oracle_b) > 1.0e-6);

    // At exponent one, both orders reduce to ordinary linear-power addition.
    config.exponent = 1.0;
    assert(accumulate_backward_maskers(input, config, result));
    double linear_sum = 0.0;
    for (std::size_t i = 0; i < active_count; ++i)
        linear_sum += contributions[i];
    assert(std::abs(result.accumulated_excess_power - linear_sum) < 1.0e-12);
    config.order = BackwardMaskingAccumulationOrder::sum_then_compress;
    assert(accumulate_backward_maskers(input, config, result));
    assert(std::abs(result.accumulated_excess_power - linear_sum) < 1.0e-12);

    // Permuting independent masker contributions does not change either order.
    BackwardMaskingAccumulationInput permuted = input;
    permuted.contributions[0] = input.contributions[2];
    permuted.contributions[2] = input.contributions[0];
    config.exponent = exponent;
    config.order = BackwardMaskingAccumulationOrder::compress_then_sum;
    BackwardMaskingAccumulationEstimate permuted_result{};
    assert(accumulate_backward_maskers(input, config, result));
    assert(accumulate_backward_maskers(permuted, config, permuted_result));
    assert(std::abs(result.accumulated_excess_power -
                    permuted_result.accumulated_excess_power) < 1.0e-12);

    BackwardMaskingAccumulationInput zeros{};
    zeros.contribution_count = 2u;
    config.order = BackwardMaskingAccumulationOrder::sum_then_compress;
    assert(accumulate_backward_maskers(zeros, config, result));
    assert(result.accumulated_excess_power == 0.0);

    BackwardMaskingAccumulationInput invalid{};
    assert(!accumulate_backward_maskers(invalid, config, result));
    assert(result.status == BackwardMaskingAccumulationStatus::invalid_input);
    invalid.contribution_count = kMaximumBackwardMaskers + 1u;
    assert(!accumulate_backward_maskers(invalid, config, result));
    invalid.contribution_count = 1u;
    invalid.contributions[0] = -1.0;
    assert(!accumulate_backward_maskers(invalid, config, result));
    invalid.contributions[0] = std::numeric_limits<double>::quiet_NaN();
    assert(!accumulate_backward_maskers(invalid, config, result));

    config.reference_power = 0.0;
    assert(!accumulate_backward_maskers(input, config, result));
    config.reference_power = 1.0;
    config.exponent = 0.0;
    assert(!accumulate_backward_maskers(input, config, result));
    config.exponent = 1.0;
    config.order = static_cast<BackwardMaskingAccumulationOrder>(99);
    assert(!accumulate_backward_maskers(input, config, result));

    // Overflow must fail explicitly, never return infinity or a clipped guess.
    BackwardMaskingAccumulationInput huge{};
    huge.contribution_count = 2u;
    huge.contributions[0] = std::numeric_limits<double>::max();
    huge.contributions[1] = std::numeric_limits<double>::max();
    config.order = BackwardMaskingAccumulationOrder::sum_then_compress;
    config.reference_power = 1.0;
    config.exponent = 0.5;
    assert(!accumulate_backward_maskers(huge, config, result));
    assert(result.status == BackwardMaskingAccumulationStatus::numerical_failure);
    config.order = BackwardMaskingAccumulationOrder::compress_then_sum;
    assert(accumulate_backward_maskers(huge, config, result));
    assert(result.status == BackwardMaskingAccumulationStatus::valid);
    assert(std::isfinite(result.accumulated_excess_power));
    assert(result.accumulated_excess_power > 0.0);


    BackwardMaskingAccumulationBoundsInput bounded{};
    bounded.contribution_count = 3u;
    bounded.contributions[0] = {0.2, 0.4};
    bounded.contributions[1] = {0.1, 0.3};
    bounded.contributions[2] = {0.05, 0.2};
    BackwardMaskingAccumulationBoundsEstimate bounded_result{};
    config.reference_power = reference;
    config.exponent = exponent;
    config.order = BackwardMaskingAccumulationOrder::sum_then_compress;
    assert(accumulate_backward_masker_bounds(bounded, config, bounded_result));
    assert(std::abs(bounded_result.minimum_accumulated_excess_power -
        oracle_compress(0.35, reference, exponent)) < 1.0e-12);
    assert(std::abs(bounded_result.maximum_accumulated_excess_power -
        oracle_compress(0.9, reference, exponent)) < 1.0e-12);
    config.order = BackwardMaskingAccumulationOrder::compress_then_sum;
    assert(accumulate_backward_masker_bounds(bounded, config, bounded_result));
    double lower_oracle = 0.0, upper_oracle = 0.0;
    for (std::size_t i = 0; i < bounded.contribution_count; ++i) {
        lower_oracle += oracle_compress(bounded.contributions[i].minimum_excess_power,
                                        reference, exponent);
        upper_oracle += oracle_compress(bounded.contributions[i].maximum_excess_power,
                                        reference, exponent);
    }
    assert(std::abs(bounded_result.minimum_accumulated_excess_power-lower_oracle)<1e-12);
    assert(std::abs(bounded_result.maximum_accumulated_excess_power-upper_oracle)<1e-12);
    assert(bounded_result.minimum_accumulated_excess_power <=
           bounded_result.maximum_accumulated_excess_power);
    for (double a0 : {0.2,0.4}) for (double a1 : {0.1,0.3})
        for (double a2 : {0.05,0.2}) {
            const double point_values[] = {a0,a1,a2};
            assert(oracle_compress_then_sum(point_values,3u,reference,exponent) >=
                   bounded_result.minimum_accumulated_excess_power-1e-12);
            assert(oracle_compress_then_sum(point_values,3u,reference,exponent) <=
                   bounded_result.maximum_accumulated_excess_power+1e-12);
        }
    // End-to-end: timing uncertainty -> backward kernel bounds -> accumulator.
    const TemporalUncertaintyResult timing{TemporalUncertaintyRelation::backward,0.001,0.006};
    BackwardMaskingBounds kernel_bounds{};
    assert(estimate_backward_masking_bounds(2.0,timing,temporal,kernel_bounds));
    assert(kernel_bounds.status==BackwardMaskingBoundsStatus::valid);
    BackwardMaskingAccumulationBoundsInput routed{};
    routed.contribution_count=1u;
    routed.contributions[0]={kernel_bounds.minimum_excess_masking_power,
                             kernel_bounds.maximum_excess_masking_power};
    config.exponent=1.0;
    assert(accumulate_backward_masker_bounds(routed,config,bounded_result));
    assert(std::abs(bounded_result.minimum_accumulated_excess_power-
                    kernel_bounds.minimum_excess_masking_power)<1e-12);
    assert(std::abs(bounded_result.maximum_accumulated_excess_power-
                    kernel_bounds.maximum_excess_masking_power)<1e-12);

    BackwardMaskingAccumulationBoundsInput bad_bounds = bounded;
    bad_bounds.contributions[1].maximum_excess_power = -1.0;
    assert(!accumulate_backward_masker_bounds(bad_bounds,config,bounded_result));
    assert(bounded_result.status == BackwardMaskingAccumulationStatus::invalid_input);
    bad_bounds = bounded;
    bad_bounds.contributions[0].minimum_excess_power = 0.5;
    assert(!accumulate_backward_masker_bounds(bad_bounds,config,bounded_result));
    assert(bounded_result.status == BackwardMaskingAccumulationStatus::invalid_input);
    BackwardMaskingAccumulationBoundsInput huge_bounds{};
    huge_bounds.contribution_count = 2u;
    huge_bounds.contributions[0] = {0.0,std::numeric_limits<double>::max()};
    huge_bounds.contributions[1] = {0.0,std::numeric_limits<double>::max()};
    config.exponent = 0.5;
    config.order = BackwardMaskingAccumulationOrder::sum_then_compress;
    assert(!accumulate_backward_masker_bounds(huge_bounds,config,bounded_result));
    assert(bounded_result.status == BackwardMaskingAccumulationStatus::numerical_failure);
    config.order = BackwardMaskingAccumulationOrder::compress_then_sum;
    assert(accumulate_backward_masker_bounds(huge_bounds,config,bounded_result));
    assert(bounded_result.status == BackwardMaskingAccumulationStatus::valid);
    assert(std::isfinite(bounded_result.maximum_accumulated_excess_power));
    assert(bounded_result.maximum_accumulated_excess_power > 0.0);

    return 0;
}
