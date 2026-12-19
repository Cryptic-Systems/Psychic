#include "psychoacoustic_temporal_boundary_uncertainty.h"
#include <algorithm>
#include <cmath>
namespace dsp::psychoacoustic::research {
namespace {
bool valid(const TemporalIntervalEstimate& value) noexcept {
    return std::isfinite(value.interval.onset_seconds) &&
        std::isfinite(value.interval.offset_seconds) &&
        std::isfinite(value.onset_uncertainty_seconds) &&
        std::isfinite(value.offset_uncertainty_seconds) &&
        value.interval.offset_seconds > value.interval.onset_seconds &&
        value.onset_uncertainty_seconds >= 0.0 &&
        value.offset_uncertainty_seconds >= 0.0;
}
}
TemporalUncertaintyResult classify_temporal_relation(
    const TemporalIntervalEstimate& masker,
    const TemporalIntervalEstimate& probe) noexcept {
    TemporalUncertaintyResult result{};
    if (!valid(masker) || !valid(probe)) return result;
    const double mo_lo = masker.interval.onset_seconds - masker.onset_uncertainty_seconds;
    const double mo_hi = masker.interval.onset_seconds + masker.onset_uncertainty_seconds;
    const double mf_lo = masker.interval.offset_seconds - masker.offset_uncertainty_seconds;
    const double mf_hi = masker.interval.offset_seconds + masker.offset_uncertainty_seconds;
    const double po_lo = probe.interval.onset_seconds - probe.onset_uncertainty_seconds;
    const double po_hi = probe.interval.onset_seconds + probe.onset_uncertainty_seconds;
    const double pf_lo = probe.interval.offset_seconds - probe.offset_uncertainty_seconds;
    const double pf_hi = probe.interval.offset_seconds + probe.offset_uncertainty_seconds;
    const double values[] = {mo_lo, mo_hi, mf_lo, mf_hi, po_lo, po_hi, pf_lo, pf_hi};
    for (double value : values) if (!std::isfinite(value)) return result;
    // If an event could collapse or reverse under its uncertainty bounds,
    // its temporal extent is not established well enough to route.
    if (mo_hi >= mf_lo || po_hi >= pf_lo) {
        result.relation = TemporalUncertaintyRelation::ambiguous;
        return result;
    }
    if (mf_hi <= po_lo) {
        result.relation = TemporalUncertaintyRelation::forward;
        result.minimum_gap_seconds = po_lo - mf_hi;
        result.maximum_gap_seconds = po_hi - mf_lo;
    } else if (pf_hi <= mo_lo) {
        result.relation = TemporalUncertaintyRelation::backward;
        result.minimum_gap_seconds = mo_lo - pf_hi;
        result.maximum_gap_seconds = mo_hi - pf_lo;
    } else if (std::max(mo_hi, po_hi) < std::min(mf_lo, pf_lo)) {
        result.relation = TemporalUncertaintyRelation::simultaneous;
    } else {
        result.relation = TemporalUncertaintyRelation::ambiguous;
    }
    if (!std::isfinite(result.minimum_gap_seconds) ||
        !std::isfinite(result.maximum_gap_seconds) ||
        result.minimum_gap_seconds < 0.0 ||
        result.maximum_gap_seconds < result.minimum_gap_seconds) {
        return TemporalUncertaintyResult{};
    }
    return result;
}
}
