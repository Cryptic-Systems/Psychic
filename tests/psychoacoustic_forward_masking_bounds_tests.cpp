#include "psychoacoustic_forward_masking_bounds.h"
#include <cassert>
#include <cmath>
#include <limits>
using namespace dsp::psychoacoustic::research;
int main() {
    ForwardMaskingConfig config{};
    config.term_count = 2;
    config.terms[0] = {0.6, 0.01};
    config.terms[1] = {0.3, 0.04};
    config.maximum_gap_seconds = 0.1;
    config.duration_sensitivity = 0.2;
    const TemporalUncertaintyResult timing{
        TemporalUncertaintyRelation::forward, 0.01, 0.03};
    ForwardMaskingBounds bounds{};
    assert(estimate_forward_masking_bounds(4.0, 0.05, timing, config, bounds));
    assert(bounds.status == ForwardMaskingBoundsStatus::valid);
    ForwardMaskingEstimate early{}, late{};
    assert(estimate_forward_masking({4.0, 0.01, 0.05}, config, early));
    assert(estimate_forward_masking({4.0, 0.03, 0.05}, config, late));
    assert(std::abs(bounds.maximum_kernel_value - early.normalized_kernel_value) < 1e-12);
    assert(std::abs(bounds.minimum_kernel_value - late.normalized_kernel_value) < 1e-12);
    assert(bounds.minimum_kernel_value <= bounds.maximum_kernel_value);
    assert(bounds.minimum_excess_masking_power <= bounds.maximum_excess_masking_power);

    auto crosses_support = timing;
    crosses_support.maximum_gap_seconds = 0.12;
    assert(estimate_forward_masking_bounds(4.0, 0.05, crosses_support, config, bounds));
    assert(bounds.status == ForwardMaskingBoundsStatus::valid);
    assert(bounds.minimum_kernel_value == 0.0);
    assert(bounds.minimum_excess_masking_power == 0.0);
    assert(bounds.maximum_kernel_value > 0.0);

    auto beyond_support = timing;
    beyond_support.minimum_gap_seconds = 0.11;
    beyond_support.maximum_gap_seconds = 0.12;
    assert(estimate_forward_masking_bounds(4.0, 0.05, beyond_support, config, bounds));
    assert(bounds.status == ForwardMaskingBoundsStatus::outside_support);

    auto ambiguous = timing;
    ambiguous.relation = TemporalUncertaintyRelation::ambiguous;
    assert(estimate_forward_masking_bounds(4.0, 0.05, ambiguous, config, bounds));
    assert(bounds.status == ForwardMaskingBoundsStatus::ambiguous_timing);
    auto malformed_ambiguous = ambiguous;
    malformed_ambiguous.maximum_gap_seconds = std::numeric_limits<double>::infinity();
    assert(!estimate_forward_masking_bounds(4.0, 0.05, malformed_ambiguous, config, bounds));
    assert(bounds.status == ForwardMaskingBoundsStatus::invalid_input);

    auto backward = timing;
    backward.relation = TemporalUncertaintyRelation::backward;
    assert(estimate_forward_masking_bounds(4.0, 0.05, backward, config, bounds));
    assert(bounds.status == ForwardMaskingBoundsStatus::wrong_temporal_relation);

    auto malformed = timing;
    malformed.maximum_gap_seconds = -1.0;
    assert(!estimate_forward_masking_bounds(4.0, 0.05, malformed, config, bounds));
    assert(bounds.status == ForwardMaskingBoundsStatus::invalid_input);
    return 0;
}
