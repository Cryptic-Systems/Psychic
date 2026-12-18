#include "psychoacoustic_temporal_routing.h"
#include <cmath>
namespace dsp::psychoacoustic::research {
TemporalRoutingResult classify_temporal_relation(const TemporalInterval& masker,
 const TemporalInterval& probe) noexcept {
 TemporalRoutingResult result{};
 if(!std::isfinite(masker.onset_seconds)||!std::isfinite(masker.offset_seconds)||
    !std::isfinite(probe.onset_seconds)||!std::isfinite(probe.offset_seconds)||
    masker.offset_seconds<=masker.onset_seconds||
    probe.offset_seconds<=probe.onset_seconds) return result;
 if(masker.offset_seconds<=probe.onset_seconds){
  result.relation=TemporalRelation::forward;
  result.gap_seconds=probe.onset_seconds-masker.offset_seconds;
 }else if(probe.offset_seconds<=masker.onset_seconds){
  result.relation=TemporalRelation::backward;
  result.gap_seconds=masker.onset_seconds-probe.offset_seconds;
 }else{
  result.relation=TemporalRelation::simultaneous;
  result.gap_seconds=0.0;
 }
 if(!std::isfinite(result.gap_seconds)){
  result=TemporalRoutingResult{};
 }
 return result;
}
}
