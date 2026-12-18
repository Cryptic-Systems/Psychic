#include "psychoacoustic_temporal_boundary_uncertainty.h"
#include <cassert>
#include <cmath>
#include <limits>
using namespace dsp::psychoacoustic::research;
int main() {
    auto r = classify_temporal_relation({{0.0, 0.1}, 0.002, 0.003},
                                        {{0.12, 0.2}, 0.004, 0.005});
    assert(r.relation == TemporalUncertaintyRelation::forward);
    assert(std::abs(r.minimum_gap_seconds - 0.013) < 1e-12);
    assert(std::abs(r.maximum_gap_seconds - 0.029) < 1e-12);

    r = classify_temporal_relation({{0.0, 0.1}, 0.0, 0.0},
                                   {{0.1, 0.2}, 0.0, 0.0});
    assert(r.relation == TemporalUncertaintyRelation::forward);
    assert(r.minimum_gap_seconds == 0.0 && r.maximum_gap_seconds == 0.0);

    r = classify_temporal_relation({{0.12, 0.2}, 0.002, 0.003},
                                   {{0.0, 0.1}, 0.004, 0.005});
    assert(r.relation == TemporalUncertaintyRelation::backward);
    assert(r.minimum_gap_seconds >= 0.0);
    assert(r.maximum_gap_seconds >= r.minimum_gap_seconds);

    r = classify_temporal_relation({{0.0, 0.2}, 0.001, 0.001},
                                   {{0.05, 0.1}, 0.001, 0.001});
    assert(r.relation == TemporalUncertaintyRelation::simultaneous);

    // Nominal separation is not enough when the boundary uncertainty spans it.
    r = classify_temporal_relation({{0.0, 0.1}, 0.0, 0.01},
                                   {{0.105, 0.2}, 0.01, 0.0});
    assert(r.relation == TemporalUncertaintyRelation::ambiguous);

    // A nominal overlap is not guaranteed when uncertainty can remove it.
    r = classify_temporal_relation({{0.0, 0.1}, 0.0, 0.02},
                                   {{0.09, 0.2}, 0.02, 0.0});
    assert(r.relation == TemporalUncertaintyRelation::ambiguous);

    // An uncertainty envelope that permits a zero/reversed event is ambiguous.
    r = classify_temporal_relation({{0.0, 0.1}, 0.06, 0.05},
                                   {{0.2, 0.3}, 0.0, 0.0});
    assert(r.relation == TemporalUncertaintyRelation::ambiguous);

    const double nan = std::numeric_limits<double>::quiet_NaN();
    r = classify_temporal_relation({{0.0, 0.1}, nan, 0.0},
                                   {{0.2, 0.3}, 0.0, 0.0});
    assert(r.relation == TemporalUncertaintyRelation::invalid_input);
    r = classify_temporal_relation({{0.0, 0.1}, -0.001, 0.0},
                                   {{0.2, 0.3}, 0.0, 0.0});
    assert(r.relation == TemporalUncertaintyRelation::invalid_input);
    return 0;
}
