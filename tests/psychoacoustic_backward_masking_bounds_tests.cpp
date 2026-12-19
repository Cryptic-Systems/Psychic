#include "psychoacoustic_backward_masking_bounds.h"
#include <cassert>
#include <cmath>
#include <limits>
using namespace dsp::psychoacoustic::research;
int main() {
    BackwardMaskingConfig config{};
    config.term_count = 2;
    config.maximum_lead_seconds = 0.025;
    config.terms[0] = {0.45, 0.003};
    config.terms[1] = {0.25, 0.009};
    const TemporalUncertaintyResult timing{
        TemporalUncertaintyRelation::backward, 0.002, 0.008};
    BackwardMaskingBounds bounds{};
    assert(estimate_backward_masking_bounds(2.0, timing, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::valid);
    BackwardMaskingEstimate early{}, late{};
    assert(estimate_backward_masking({2.0, 0.002}, config, early));
    assert(estimate_backward_masking({2.0, 0.008}, config, late));
    assert(std::abs(bounds.maximum_kernel_value - early.normalized_kernel_value) < 1e-12);
    assert(std::abs(bounds.minimum_kernel_value - late.normalized_kernel_value) < 1e-12);
    assert(std::abs(bounds.maximum_excess_masking_power - early.excess_masking_power) < 1e-12);
    assert(std::abs(bounds.minimum_excess_masking_power - late.excess_masking_power) < 1e-12);

    auto crosses_support = timing;
    crosses_support.maximum_gap_seconds = 0.03;
    assert(estimate_backward_masking_bounds(2.0, crosses_support, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::valid);
    assert(bounds.minimum_kernel_value == 0.0);
    assert(bounds.minimum_excess_masking_power == 0.0);
    assert(bounds.maximum_kernel_value > 0.0);

    auto beyond_support = timing;
    beyond_support.minimum_gap_seconds = 0.026;
    beyond_support.maximum_gap_seconds = 0.03;
    assert(estimate_backward_masking_bounds(2.0, beyond_support, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::outside_support);

    auto ambiguous = timing;
    ambiguous.relation = TemporalUncertaintyRelation::ambiguous;
    assert(estimate_backward_masking_bounds(2.0, ambiguous, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::ambiguous_timing);
    auto malformed_ambiguous = ambiguous;
    malformed_ambiguous.minimum_gap_seconds = -0.001;
    assert(!estimate_backward_masking_bounds(2.0, malformed_ambiguous, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::invalid_input);
    auto forward = timing;
    forward.relation = TemporalUncertaintyRelation::forward;
    assert(estimate_backward_masking_bounds(2.0, forward, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::wrong_temporal_relation);
    auto simultaneous = timing;
    simultaneous.relation = TemporalUncertaintyRelation::simultaneous;
    assert(estimate_backward_masking_bounds(2.0, simultaneous, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::wrong_temporal_relation);

    auto malformed = timing;
    malformed.maximum_gap_seconds = -1.0;
    assert(!estimate_backward_masking_bounds(2.0, malformed, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::invalid_input);
    assert(!estimate_backward_masking_bounds(-1.0, timing, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::invalid_input);
    assert(!estimate_backward_masking_bounds(
        2.0, timing, BackwardMaskingConfig{}, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::invalid_input);

    auto invalid_timing = timing;
    invalid_timing.relation = TemporalUncertaintyRelation::invalid_input;
    assert(!estimate_backward_masking_bounds(2.0, invalid_timing, config, bounds));
    assert(bounds.status == BackwardMaskingBoundsStatus::invalid_input);
    return 0;
}
