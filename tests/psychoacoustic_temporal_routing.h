#ifndef PSYCHOACOUSTIC_TEMPORAL_ROUTING_H
#define PSYCHOACOUSTIC_TEMPORAL_ROUTING_H
#include <cstdint>
namespace dsp::psychoacoustic::research {
struct TemporalInterval { double onset_seconds=0.0; double offset_seconds=0.0; };
enum class TemporalRelation : std::uint8_t { forward, backward, simultaneous, invalid_interval };
struct TemporalRoutingResult {
 TemporalRelation relation=TemporalRelation::invalid_interval;
 double gap_seconds=0.0;
};
// Intervals are half-open [onset, offset). Exact contact is nonsimultaneous
// with a zero gap; positive-duration intersection is simultaneous overlap.
TemporalRoutingResult classify_temporal_relation(const TemporalInterval& masker,
 const TemporalInterval& probe) noexcept;
}
#endif
