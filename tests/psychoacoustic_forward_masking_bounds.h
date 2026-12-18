#ifndef PSYCHOACOUSTIC_FORWARD_MASKING_BOUNDS_H
#define PSYCHOACOUSTIC_FORWARD_MASKING_BOUNDS_H
#include "psychoacoustic_forward_masking.h"
#include "psychoacoustic_temporal_boundary_uncertainty.h"
namespace dsp::psychoacoustic::research {
enum class ForwardMaskingBoundsStatus : unsigned char {
    valid, outside_support, ambiguous_timing, wrong_temporal_relation,
    invalid_input, numerical_failure
};
struct ForwardMaskingBounds {
    ForwardMaskingBoundsStatus status = ForwardMaskingBoundsStatus::invalid_input;
    double minimum_kernel_value = 0.0;
    double maximum_kernel_value = 0.0;
    double minimum_excess_masking_power = 0.0;
    double maximum_excess_masking_power = 0.0;
};
// Propagates a deterministic forward-gap interval through the monotone
// forward kernel. No probability distribution or confidence is inferred.
bool estimate_forward_masking_bounds(
    double masker_power,
    double masker_duration_seconds,
    const TemporalUncertaintyResult& timing,
    const ForwardMaskingConfig& config,
    ForwardMaskingBounds& output) noexcept;
}
#endif
