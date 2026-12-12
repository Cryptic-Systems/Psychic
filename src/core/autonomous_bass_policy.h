#pragma once
/*
 * Deterministic whole-track autonomous bass policy.
 * Host/control-thread only; never touches the audio callback or applies DSP.
 */
#include "track_scan_session.h"
#include "bass_character_intelligence.h"
#include "adaptive_headroom_budget.h"
#include <algorithm>
#include <cmath>
namespace dsp {
enum class AutonomousBassStrategy : uint32_t { ConservativeShelf=0, VirtualBass=1, Hybrid=2 };
struct AutonomousBassContext {
 float output_low_frequency_capability=0.f, output_profile_confidence=0.f;
 float listener_bass_preference_db=0.f, listener_preference_confidence=0.f;
 float available_headroom_db=0.f, maximum_bass_boost_db=4.f;
 bool model_character_accepted=false;
 BassCharacter model_character=BassCharacter::Indeterminate;
 float model_character_confidence=0.f;
};
struct AutonomousBassDecision {
 bool valid=false; float confidence=0.f;
 AutonomousBassStrategy strategy=AutonomousBassStrategy::ConservativeShelf;
 float target_boost_db=0.f, virtual_bass_intensity=0.f, crossover_hz=0.f, headroom_required_db=0.f;
 uint32_t reasons=0;
 BassCharacter bass_character=BassCharacter::Indeterminate;
 float bass_character_confidence=0.f;
};
enum AutonomousBassReason : uint32_t {
 kBassReasonSparseLowEnd=1u<<0, kBassReasonBassProminent=1u<<1,
 kBassReasonDenseMastering=1u<<2, kBassReasonTransientRich=1u<<3,
 kBassReasonLimitedOutput=1u<<4, kBassReasonListenerPreference=1u<<5,
 kBassReasonHeadroomLimited=1u<<6
};
struct AutonomousBassAllocation {
 bool valid=false;
 float granted_bass_boost_db=0.f;
 float remaining_headroom_db=0.f;
 HeadroomAllocation shared{};
};
class AutonomousBassPolicy {
public:
 static AutonomousBassAllocation allocate_shared(
     const AutonomousBassDecision& decision, HeadroomDemand demand) noexcept {
  AutonomousBassAllocation out{};
  if(!decision.valid || !std::isfinite(decision.target_boost_db) ||
     decision.target_boost_db<0.f || decision.target_boost_db>12.f) return out;
  const auto index=static_cast<std::size_t>(HeadroomConsumer::BassEnhancement);
  demand.requested_db[index]=std::min(demand.requested_db[index],decision.target_boost_db);
  if(demand.requested_db[index]<=0.f) demand.requested_db[index]=decision.target_boost_db;
  out.shared=UnifiedHeadroomAllocator::allocate(demand);
  out.granted_bass_boost_db=out.shared.granted_db[index];
  out.remaining_headroom_db=out.shared.remaining_db;
  out.valid=true;
  return out;
 }
 static AutonomousBassDecision decide(const TrackScanSnapshot& scan,
                                       const AutonomousBassContext& c) noexcept {
  AutonomousBassDecision out{};
  if(scan.state!=TrackScanState::Completed || !scan.report_ready ||
     !scan.intelligence.sufficient_data) return out;
  const auto& a=scan.analysis;
  const BassCharacterReport heuristic_character = BassCharacterIntelligence::classify(a);
  const bool use_model_character = c.model_character_accepted &&
      static_cast<uint32_t>(c.model_character) <=
          static_cast<uint32_t>(BassCharacter::BroadOrBalanced) &&
      fr(c.model_character_confidence, .60f, 1.f);
  const BassCharacter selected_character = use_model_character
      ? c.model_character : heuristic_character.character;
  const float selected_confidence = use_model_character
      ? c.model_character_confidence : heuristic_character.confidence;
  out.bass_character = selected_character;
  out.bass_character_confidence = selected_confidence;
  if(!fr(a.duration_seconds,5.0,86400.0) || !fr(a.active_seconds,3.0,a.duration_seconds) ||
     !fr(a.bass_prominence_db,-144.f,144.f) || !fr(a.crest_p90_db,0.f,36.f) ||
     !fr(a.high_crest_seconds_ratio,0.f,1.f) || !fr(a.spectral_confidence,0.f,1.f) ||
     scan.intelligence.finding_count>scan.intelligence.findings.size() ||
     !fr(c.output_low_frequency_capability,0.f,1.f) || !fr(c.output_profile_confidence,0.f,1.f) ||
     !fr(c.listener_bass_preference_db,-12.f,12.f) ||
     !fr(c.listener_preference_confidence,0.f,1.f) ||
     !fr(c.available_headroom_db,0.f,48.f) || !fr(c.maximum_bass_boost_db,0.f,12.f)) return out;
  for(std::size_t i=0;i<scan.intelligence.finding_count;++i)
   if(!fr(scan.intelligence.findings[i].confidence,0.f,1.f) ||
      !fr(scan.intelligence.findings[i].primary_evidence,-144.f,144.f) ||
      !fr(scan.intelligence.findings[i].secondary_evidence,-144.f,144.f)) return out;
  const auto has=[&](TrackTrait t) noexcept {
   for(std::size_t i=0;i<scan.intelligence.finding_count && i<scan.intelligence.findings.size();++i)
    if(scan.intelligence.findings[i].trait==t && scan.intelligence.findings[i].confidence>=.25f) return true;
   return false;
  };
  const bool sparse=a.bass_prominence_db<=-12.f;
  const bool prominent=has(TrackTrait::BassProminent), dense=has(TrackTrait::ConsistentlyLoud),
             transient=has(TrackTrait::TransientRich);
  if(sparse) out.reasons|=kBassReasonSparseLowEnd;
  if(prominent) out.reasons|=kBassReasonBassProminent;
  if(dense) out.reasons|=kBassReasonDenseMastering;
  if(transient) out.reasons|=kBassReasonTransientRich;
  float target=2.f+(sparse?1.f:0.f)-(prominent?1.5f:0.f)-(dense?.8f:0.f)-(transient?.7f:0.f);
  const float capability=c.output_profile_confidence>=.5f?c.output_low_frequency_capability:.5f;
  if(c.output_profile_confidence>=.5f && capability<.45f) {
   out.reasons|=kBassReasonLimitedOutput;
   if(sparse) {
    out.strategy=AutonomousBassStrategy::Hybrid;
    out.virtual_bass_intensity=.20f+.15f*(.45f-capability)/.45f;
    out.crossover_hz=110.f+30.f*(.45f-capability)/.45f;
   }
  }
  if(c.listener_preference_confidence>=.5f) {
   target+=c.listener_bass_preference_db*.15f;
   out.reasons|=kBassReasonListenerPreference;
  }
  // Character-aware restraint: deep/upper-band dominance already supplies
  // substantial bass energy; transient-heavy material is especially prone to
  // peak and pumping problems. Indeterminate evidence receives the strongest
  // conservative reduction. These factors affect the requested target only;
  // the shared allocator remains the final authority on available headroom.
  float character_scale = 1.f;
  if (selected_confidence >= .60f) {
   switch (selected_character) {
    case BassCharacter::DeepSubDominant: character_scale = .78f; break;
    case BassCharacter::UpperBassDominant: character_scale = .82f; break;
    case BassCharacter::TransientWeighted: character_scale = .65f; break;
    case BassCharacter::BroadOrBalanced: character_scale = 1.f; break;
    case BassCharacter::Indeterminate: character_scale = .65f; break;
   }
  } else {
   character_scale = .65f;
  }
  target=std::max(0.f,target*(.65f+.35f*capability)*character_scale);
  const float ceiling=std::min(c.available_headroom_db,c.maximum_bass_boost_db);
  if(target>ceiling) out.reasons|=kBassReasonHeadroomLimited;
  out.target_boost_db=std::max(0.f,std::min(target,ceiling));
  out.headroom_required_db=out.target_boost_db;
  float confidence=.55f+a.spectral_confidence*.20f+
   (scan.intelligence.finding_count>0?.10f:0.f)+
   (c.output_profile_confidence>=.5f?.10f:0.f)+
   (c.listener_preference_confidence>=.5f?.05f:0.f);
  out.confidence=std::max(0.f,std::min(1.f,confidence)); out.valid=true;
  return out;
 }
private:
 static bool fr(double v,double lo,double hi) noexcept {return std::isfinite(v)&&v>=lo&&v<=hi;}
 static bool fr(float v,float lo,float hi) noexcept {return std::isfinite(v)&&v>=lo&&v<=hi;}
};
} // namespace dsp
