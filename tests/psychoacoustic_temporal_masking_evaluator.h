#ifndef PSYCHOACOUSTIC_TEMPORAL_MASKING_EVALUATOR_H
#define PSYCHOACOUSTIC_TEMPORAL_MASKING_EVALUATOR_H
#include "psychoacoustic_forward_masking_bounds.h"
#include "psychoacoustic_backward_masking_bounds.h"
namespace dsp::psychoacoustic::research {
enum class TemporalMaskingDispatchStatus : unsigned char {
    forward_estimate, backward_estimate, simultaneous_requires_static_model,
    ambiguous_timing, outside_support, invalid_input, numerical_failure
};
struct TemporalMaskingEvaluation {
    TemporalMaskingDispatchStatus status = TemporalMaskingDispatchStatus::invalid_input;
    ForwardMaskingBounds forward{};
    BackwardMaskingBounds backward{};
};
// Dispatches one event pair to exactly one temporal path. Simultaneous overlap
// is deliberately handed to the separate static masking model; it is not
// added to either temporal kernel. All estimates remain deterministic bounds.
bool evaluate_temporal_masking(
    double masker_power,
    double masker_duration_seconds,
    const TemporalUncertaintyResult& timing,
    const ForwardMaskingConfig& forward_config,
    const BackwardMaskingConfig& backward_config,
    TemporalMaskingEvaluation& output) noexcept;
}
#endif
