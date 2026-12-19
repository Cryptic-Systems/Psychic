#ifndef PSYCHOACOUSTIC_BACKWARD_MASKING_BOUNDS_H
#define PSYCHOACOUSTIC_BACKWARD_MASKING_BOUNDS_H
#include "psychoacoustic_backward_masking.h"
#include "psychoacoustic_temporal_boundary_uncertainty.h"
namespace dsp::psychoacoustic::research {
enum class BackwardMaskingBoundsStatus : unsigned char {
    valid, outside_support, ambiguous_timing, wrong_temporal_relation,
    invalid_input, numerical_failure
};
struct BackwardMaskingBounds {
    BackwardMaskingBoundsStatus status = BackwardMaskingBoundsStatus::invalid_input;
    double minimum_kernel_value = 0.0;
    double maximum_kernel_value = 0.0;
    double minimum_excess_masking_power = 0.0;
    double maximum_excess_masking_power = 0.0;
};
// Propagates a deterministic backward-gap interval through the monotone
// backward kernel. No probability distribution or confidence is inferred.
bool estimate_backward_masking_bounds(
    double masker_power,
    const TemporalUncertaintyResult& timing,
    const BackwardMaskingConfig& config,
    BackwardMaskingBounds& output) noexcept;
}
#endif
