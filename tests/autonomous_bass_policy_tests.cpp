#include "core/autonomous_bass_policy.h"
#include <cmath>
using namespace dsp;
static TrackScanSnapshot scan_for(float p,bool loud=false,bool transient=false) {
 TrackScanSnapshot s{}; s.state=TrackScanState::Completed;s.report_ready=true;
 s.analysis.duration_seconds=180;s.analysis.active_seconds=170;s.analysis.bass_prominence_db=p;
 s.analysis.crest_p90_db=transient?16.f:7.f;s.analysis.high_crest_seconds_ratio=transient?.35f:.02f;
 s.analysis.spectral_confidence=.9f;s.intelligence.sufficient_data=true;
 if(loud)s.intelligence.findings[s.intelligence.finding_count++]={TrackTrait::ConsistentlyLoud,.9f,-8.f,4.f};
 if(transient)s.intelligence.findings[s.intelligence.finding_count++]={TrackTrait::TransientRich,.9f,16.f,.35f};
 return s;
}
int main(){
 AutonomousBassContext c{};c.output_low_frequency_capability=.9f;c.output_profile_confidence=.9f;
 c.available_headroom_db=4.f;c.maximum_bass_boost_db=4.f;
 auto sparse=AutonomousBassPolicy::decide(scan_for(-15.f),c);
 if(sparse.bass_character!=BassCharacter::BroadOrBalanced ||
    sparse.bass_character_confidence<.6f) return 13;
 auto deep_scan=scan_for(-15.f);
 deep_scan.analysis.band_prominence_db={{-5.f,-6.f,-20.f,-22.f,-28.f,-30.f,-32.f,-34.f}};
 auto deep_decision=AutonomousBassPolicy::decide(deep_scan,c);
 if(!deep_decision.valid || deep_decision.bass_character!=BassCharacter::DeepSubDominant ||
    deep_decision.target_boost_db>=sparse.target_boost_db) return 14;
 auto transient_scan=scan_for(-15.f);
 transient_scan.analysis.band_prominence_db={{-18.f,-18.f,-18.f,-18.f,-19.f,-20.f,-21.f,-22.f}};
 transient_scan.analysis.crest_p90_db=16.f;
 transient_scan.analysis.high_crest_seconds_ratio=.35f;
 auto transient_decision=AutonomousBassPolicy::decide(transient_scan,c);
 if(!transient_decision.valid || transient_decision.bass_character!=BassCharacter::TransientWeighted ||
    transient_decision.target_boost_db>=sparse.target_boost_db) return 15;
 auto uncertain_scan=scan_for(-15.f);
 uncertain_scan.analysis.spectral_confidence=.4f;
 auto uncertain_decision=AutonomousBassPolicy::decide(uncertain_scan,c);
 if(!uncertain_decision.valid || uncertain_decision.bass_character!=BassCharacter::Indeterminate ||
    uncertain_decision.target_boost_db>=sparse.target_boost_db) return 16;
 // Accepted model evidence can affect the character policy only above
 // the hard confidence floor; an abstention leaves heuristic evidence intact.
 auto model_context=c;
 model_context.model_character_accepted=true;
 model_context.model_character=BassCharacter::BroadOrBalanced;
 model_context.model_character_confidence=.90f;
 auto model_selected=AutonomousBassPolicy::decide(deep_scan,model_context);
 if(!model_selected.valid ||
    model_selected.bass_character!=BassCharacter::BroadOrBalanced ||
    model_selected.target_boost_db<=deep_decision.target_boost_db) return 17;
 model_context.model_character_confidence=.59f;
 auto below_floor=AutonomousBassPolicy::decide(deep_scan,model_context);
 if(!below_floor.valid ||
    below_floor.bass_character!=BassCharacter::DeepSubDominant ||
    std::fabs(below_floor.target_boost_db-deep_decision.target_boost_db)>1.0e-5f) return 18;
 model_context.model_character=static_cast<BassCharacter>(99);
 auto invalid_model_class=AutonomousBassPolicy::decide(deep_scan,model_context);
 if(!invalid_model_class.valid ||
    invalid_model_class.bass_character!=BassCharacter::DeepSubDominant) return 19;
 if(!sparse.valid||sparse.target_boost_db<=0.f)return 1;
 auto prominent=AutonomousBassPolicy::decide(scan_for(-2.f),c);
 if(!prominent.valid||prominent.target_boost_db>=sparse.target_boost_db)return 2;
 auto dense=AutonomousBassPolicy::decide(scan_for(-10.f,true,true),c);
 if(!dense.valid||dense.target_boost_db>=sparse.target_boost_db)return 3;
 c.output_low_frequency_capability=.1f;
 auto limited=AutonomousBassPolicy::decide(scan_for(-15.f),c);
 if(!limited.valid||limited.strategy!=AutonomousBassStrategy::Hybrid||limited.virtual_bass_intensity<=0.f||limited.crossover_hz<110.f)return 4;
 c.available_headroom_db=0.f;auto zero=AutonomousBassPolicy::decide(scan_for(-15.f),c);
 if(!zero.valid||zero.target_boost_db!=0.f||!(zero.reasons&kBassReasonHeadroomLimited))return 5;
 c.available_headroom_db=4.f;c.output_profile_confidence=.1f;
 auto unknown=AutonomousBassPolicy::decide(scan_for(-15.f),c);
 if(!unknown.valid||unknown.strategy!=AutonomousBassStrategy::ConservativeShelf||unknown.virtual_bass_intensity!=0.f)return 6;
 c.output_profile_confidence=.9f;auto bad=scan_for(-15.f);bad.analysis.bass_prominence_db=NAN;
 if(AutonomousBassPolicy::decide(bad,c).valid)return 7;
 bad=scan_for(-15.f);bad.state=TrackScanState::Scanning;
 if(AutonomousBassPolicy::decide(bad,c).valid)return 8;
 c.listener_preference_confidence=.9f;c.listener_bass_preference_db=12.f;
 auto pref=AutonomousBassPolicy::decide(scan_for(-15.f),c);
 c.listener_bass_preference_db=-12.f;auto restrained=AutonomousBassPolicy::decide(scan_for(-15.f),c);
 if(!pref.valid||!restrained.valid||pref.target_boost_db<=restrained.target_boost_db)return 9;
 // The recommendation must compete with EQ, preamp and auto-gain in the one
 // shared pool; it must never spend the same dB twice.
 HeadroomDemand demand{}; demand.available_headroom_db=8.f;
 demand.required_peak_reduction_db=2.f; demand.safety_margin_db=1.f;
 demand.requested_db={{2.f,0.f,1.f,1.f}};
 demand.weight={{1.f,2.f,1.f,1.f}};
 auto allocated=AutonomousBassPolicy::allocate_shared(sparse,demand);
 if(!allocated.valid || allocated.granted_bass_boost_db<=0.f ||
    allocated.shared.total_granted_db>5.0001f ||
    allocated.granted_bass_boost_db> sparse.target_boost_db) return 10;
 demand.available_headroom_db=2.f;
 allocated=AutonomousBassPolicy::allocate_shared(sparse,demand);
 if(!allocated.valid || allocated.granted_bass_boost_db!=0.f) return 11;
 auto invalid_decision=sparse; invalid_decision.valid=false;
 if(AutonomousBassPolicy::allocate_shared(invalid_decision,demand).valid) return 12;
 return 0;
}
