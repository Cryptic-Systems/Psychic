#include "psychoacoustic_forward_masking.h"

#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>

using namespace dsp::psychoacoustic::research;

int main() {
    ForwardMaskingConfig config{};
    config.term_count = 2u;
    config.maximum_gap_seconds = 0.2;
    config.terms[0] = ForwardMaskingTerm{0.6, 0.02};
    config.terms[1] = ForwardMaskingTerm{0.3, 0.08};

    const double gaps[] = {0.0, 0.005, 0.01, 0.025, 0.05, 0.1, 0.2};
    double previous = std::numeric_limits<double>::infinity();
    for (double gap : gaps) {
        ForwardMaskingInput input{0.75, gap};
        ForwardMaskingEstimate result{};
        assert(estimate_forward_masking(input, config, result));
        assert(result.status == ForwardMaskingStatus::valid);
        assert(std::isfinite(result.excess_masking_power));
        assert(result.excess_masking_power >= 0.0);
        assert(result.excess_masking_power <= input.masker_power);
        assert(result.excess_masking_power <= previous);
        previous = result.excess_masking_power;
    }

    ForwardMaskingEstimate at_zero{};
    assert(estimate_forward_masking(ForwardMaskingInput{2.0, 0.0},
                                    config, at_zero));
    assert(std::abs(at_zero.normalized_kernel_value - 0.9) < 1.0e-12);
    assert(std::abs(at_zero.excess_masking_power - 1.8) < 1.0e-12);

    ForwardMaskingEstimate beyond{};
    assert(estimate_forward_masking(ForwardMaskingInput{1.0, 0.200001},
                                    config, beyond));
    assert(beyond.status == ForwardMaskingStatus::outside_support);
    assert(beyond.excess_masking_power == 0.0);

    ForwardMaskingEstimate invalid{};
    assert(!estimate_forward_masking(
        ForwardMaskingInput{-1.0, 0.01}, config, invalid));
    assert(invalid.status == ForwardMaskingStatus::invalid_input);
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, -0.01}, config, invalid));
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, 0.01},
        ForwardMaskingConfig{}, invalid));

    ForwardMaskingConfig invalid_weights = config;
    invalid_weights.terms[0].weight = 0.8;
    invalid_weights.terms[1].weight = 0.4;
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, 0.01}, invalid_weights, invalid));

    ForwardMaskingConfig invalid_tau = config;
    invalid_tau.terms[0].time_constant_seconds = 0.0;
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, 0.01}, invalid_tau, invalid));

    ForwardMaskingEstimate repeat{};
    assert(estimate_forward_masking(ForwardMaskingInput{0.75, 0.025},
                                    config, repeat));
    ForwardMaskingEstimate repeat_again{};
    assert(estimate_forward_masking(ForwardMaskingInput{0.75, 0.025},
                                    config, repeat_again));
    assert(repeat.excess_masking_power == repeat_again.excess_masking_power);

    // Duration and level are independent sweep axes. This saturating duration
    // curve is a configurable candidate, not a calibrated psychoacoustic law.
    ForwardMaskingConfig duration_config = config;
    duration_config.duration_sensitivity = 0.7;
    duration_config.duration_time_constant_seconds = 0.04;
    const double durations[] = {0.002, 0.01, 0.04, 0.1, 0.25};
    double previous_duration = -1.0;
    for (double duration : durations) {
        ForwardMaskingInput duration_input{1.0, 0.01, duration};
        ForwardMaskingEstimate duration_result{};
        assert(estimate_forward_masking(duration_input, duration_config, duration_result));
        assert(duration_result.status == ForwardMaskingStatus::valid);
        assert(duration_result.excess_masking_power >= previous_duration);
        previous_duration = duration_result.excess_masking_power;
    }
    assert(previous_duration <= 1.0);

    // Holding duration fixed, fourfold linear power produces fourfold output.
    ForwardMaskingInput level_low{0.25, 0.01, 0.04};
    ForwardMaskingInput level_high{1.0, 0.01, 0.04};
    ForwardMaskingEstimate level_low_result{}, level_high_result{};
    assert(estimate_forward_masking(level_low, duration_config, level_low_result));
    assert(estimate_forward_masking(level_high, duration_config, level_high_result));
    assert(std::abs(level_high_result.excess_masking_power -
                    4.0 * level_low_result.excess_masking_power) < 1.0e-12);

    ForwardMaskingInput invalid_duration{1.0, 0.01, -0.001};
    assert(!estimate_forward_masking(invalid_duration, duration_config, invalid));
    assert(invalid.status == ForwardMaskingStatus::invalid_input);

    std::puts("Forward masking kernel tests passed.");
    return 0;
}
