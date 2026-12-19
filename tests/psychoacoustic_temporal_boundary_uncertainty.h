#ifndef PSYCHOACOUSTIC_TEMPORAL_BOUNDARY_UNCERTAINTY_H
#define PSYCHOACOUSTIC_TEMPORAL_BOUNDARY_UNCERTAINTY_H
#include "psychoacoustic_temporal_routing.h"
namespace dsp::psychoacoustic::research {
struct TemporalIntervalEstimate {
    TemporalInterval interval{};
    double onset_uncertainty_seconds = 0.0;
    double offset_uncertainty_seconds = 0.0;
};
enum class TemporalUncertaintyRelation : unsigned char {
    forward, backward, simultaneous, ambiguous, invalid_input
};
struct TemporalUncertaintyResult {
    TemporalUncertaintyRelation relation = TemporalUncertaintyRelation::invalid_input;
    double minimum_gap_seconds = 0.0;
    double maximum_gap_seconds = 0.0;
};
// Uncertainties are symmetric absolute bounds on each supplied boundary.
// A directional result is returned only when every admissible boundary
// realization has that ordering. Simultaneous requires guaranteed positive
// overlap. All other valid-but-unresolved cases are ambiguous.
TemporalUncertaintyResult classify_temporal_relation(
    const TemporalIntervalEstimate& masker,
    const TemporalIntervalEstimate& probe) noexcept;
}
#endif
