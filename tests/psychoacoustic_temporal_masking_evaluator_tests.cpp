#include "psychoacoustic_temporal_masking_evaluator.h"
#include <cassert>
#include <limits>
using namespace dsp::psychoacoustic::research;
int main() {
    ForwardMaskingConfig forward{};
    forward.term_count = 2;
    forward.maximum_gap_seconds = 0.2;
    forward.terms[0] = {0.5, 0.01};
    forward.terms[1] = {0.25, 0.04};
    BackwardMaskingConfig backward{};
    backward.term_count = 2;
    backward.maximum_lead_seconds = 0.025;
    backward.terms[0] = {0.45, 0.003};
    backward.terms[1] = {0.25, 0.009};
    TemporalMaskingEvaluation result{};

    const TemporalUncertaintyResult fwd{TemporalUncertaintyRelation::forward, 0.002, 0.008};
    assert(evaluate_temporal_masking(2.0, 0.04, fwd, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::forward_estimate);
    assert(result.forward.status == ForwardMaskingBoundsStatus::valid);
    assert(result.backward.status == BackwardMaskingBoundsStatus::invalid_input);

    const TemporalUncertaintyResult bwd{TemporalUncertaintyRelation::backward, 0.002, 0.008};
    assert(evaluate_temporal_masking(2.0, 0.04, bwd, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::backward_estimate);
    assert(result.backward.status == BackwardMaskingBoundsStatus::valid);
    assert(result.forward.status == ForwardMaskingBoundsStatus::invalid_input);

    const TemporalUncertaintyResult overlap{TemporalUncertaintyRelation::simultaneous, 0.0, 0.0};
    assert(evaluate_temporal_masking(2.0, 0.04, overlap, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::simultaneous_requires_static_model);
    assert(result.forward.status == ForwardMaskingBoundsStatus::invalid_input);
    assert(result.backward.status == BackwardMaskingBoundsStatus::invalid_input);

    const TemporalUncertaintyResult ambiguous{TemporalUncertaintyRelation::ambiguous, 0.0, 0.0};
    assert(evaluate_temporal_masking(2.0, 0.04, ambiguous, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::ambiguous_timing);
    auto malformed_ambiguous = ambiguous;
    malformed_ambiguous.minimum_gap_seconds = std::numeric_limits<double>::quiet_NaN();
    assert(!evaluate_temporal_masking(2.0, 0.04, malformed_ambiguous, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::invalid_input);

    const TemporalUncertaintyResult invalid{TemporalUncertaintyRelation::invalid_input, 0.0, 0.0};
    assert(!evaluate_temporal_masking(2.0, 0.04, invalid, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::invalid_input);
    assert(!evaluate_temporal_masking(-1.0, 0.04, fwd, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::invalid_input);

    const TemporalUncertaintyResult beyond{TemporalUncertaintyRelation::forward, 0.21, 0.25};
    assert(evaluate_temporal_masking(2.0, 0.04, beyond, forward, backward, result));
    assert(result.status == TemporalMaskingDispatchStatus::outside_support);
    return 0;
}
