#include "psychoacoustic_backward_masking.h"

#include <cassert>
#include <cmath>
#include <limits>

using namespace dsp::psychoacoustic::research;

int main() {
    BackwardMaskingConfig config{};
    config.term_count = 2u;
    config.maximum_lead_seconds = 0.025;
    config.terms[0] = BackwardMaskingTerm{0.45, 0.003};
    config.terms[1] = BackwardMaskingTerm{0.25, 0.009};

    const double gaps[] = {0.0, 0.001, 0.003, 0.006, 0.012, 0.025};
    double previous = std::numeric_limits<double>::infinity();
    for (double gap : gaps) {
        BackwardMaskingEstimate result{};
        assert(estimate_backward_masking(
            BackwardMaskingInput{2.0, gap}, config, result));
        assert(result.status == BackwardMaskingStatus::valid);
        assert(std::isfinite(result.normalized_kernel_value));
        assert(result.normalized_kernel_value >= 0.0);
        assert(result.normalized_kernel_value <= 0.7);
        assert(result.normalized_kernel_value <= previous);
        assert(result.excess_masking_power <= 2.0);
        previous = result.normalized_kernel_value;
    }

    BackwardMaskingEstimate at_zero{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{2.0, 0.0}, config, at_zero));
    assert(std::abs(at_zero.normalized_kernel_value - 0.7) < 1.0e-12);
    assert(std::abs(at_zero.excess_masking_power - 1.4) < 1.0e-12);

    BackwardMaskingEstimate at_support{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{1.0, config.maximum_lead_seconds},
        config, at_support));
    assert(at_support.status == BackwardMaskingStatus::valid);

    BackwardMaskingEstimate outside{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.025001}, config, outside));
    assert(outside.status == BackwardMaskingStatus::outside_support);
    assert(outside.normalized_kernel_value == 0.0);
    assert(outside.excess_masking_power == 0.0);

    BackwardMaskingEstimate zero_energy{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{0.0, 0.002}, config, zero_energy));
    assert(zero_energy.status == BackwardMaskingStatus::valid);
    assert(zero_energy.excess_masking_power == 0.0);

    BackwardMaskingEstimate invalid{};
    assert(!estimate_backward_masking(
        BackwardMaskingInput{-1.0, 0.001}, config, invalid));
    assert(invalid.status == BackwardMaskingStatus::invalid_input);
    assert(!estimate_backward_masking(
        BackwardMaskingInput{1.0, -0.001}, config, invalid));
    assert(!estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.001}, BackwardMaskingConfig{}, invalid));

    BackwardMaskingConfig invalid_weight = config;
    invalid_weight.terms[0].weight = 0.9;
    invalid_weight.terms[1].weight = 0.2;
    assert(!estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.001}, invalid_weight, invalid));

    BackwardMaskingConfig invalid_tau = config;
    invalid_tau.terms[1].time_constant_seconds = 0.0;
    assert(!estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.001}, invalid_tau, invalid));

    BackwardMaskingConfig invalid_support = config;
    invalid_support.maximum_lead_seconds = 0.0;
    assert(!estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.001}, invalid_support, invalid));

    BackwardMaskingConfig non_finite = config;
    non_finite.terms[0].time_constant_seconds =
        std::numeric_limits<double>::infinity();
    assert(!estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.001}, non_finite, invalid));

    BackwardMaskingEstimate repeated{};
    BackwardMaskingEstimate repeated_again{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{0.8, 0.004}, config, repeated));
    assert(estimate_backward_masking(
        BackwardMaskingInput{0.8, 0.004}, config, repeated_again));
    assert(repeated.normalized_kernel_value ==
           repeated_again.normalized_kernel_value);

    // The backward candidate is intentionally independent: changing its
    // coefficients does not mutate or reuse any forward-masking state.
    BackwardMaskingConfig altered = config;
    altered.terms[0].time_constant_seconds = 0.001;
    BackwardMaskingEstimate altered_result{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.004}, altered, altered_result));
    BackwardMaskingEstimate original_result{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{1.0, 0.004}, config, original_result));
    assert(altered_result.normalized_kernel_value <
           original_result.normalized_kernel_value);

    return 0;
}
