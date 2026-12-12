#include "core/track_content_features.h"
#include <cmath>
#include <limits>
using namespace dsp;
int main(){
 TrackAnalysisSummary a{};a.duration_seconds=180;a.active_seconds=160;
 a.silence_seconds=20;a.spectral_confidence=.95f;a.bass_prominence_db=-8.f;
 a.crest_p90_db=14.f;a.high_crest_seconds_ratio=.2f;a.loudness_range_db=18.f;
 a.transition_seconds=12.;a.true_peak_confidence=.8f;
 a.required_output_reduction_db=2.f;
 a.band_prominence_db={{-12.f,-8.f,-4.f,0.f,2.f,4.f,1.f,-3.f}};
 auto v=TrackContentFeatureExtractor::extract(a);
 if(!v.valid||v.schema_version!=1||v.values.size()!=19)return 1;
 for(float x:v.values)if(!std::isfinite(x)||x<0.f||x>1.f)return 2;
 if(TrackContentFeatureExtractor::feature_names[0]==nullptr||
    TrackContentFeatureExtractor::feature_names[18]==nullptr)return 3;
 // Bass-heavy and treble-heavy spectral profiles must yield distinct features.
 auto bass=a; bass.band_prominence_db={{8,6,2,-8,-12,-15,-18,-20}};
 auto treble=a;treble.band_prominence_db={{-20,-18,-15,-12,-8,2,6,8}};
 auto vb=TrackContentFeatureExtractor::extract(bass);
 auto vt=TrackContentFeatureExtractor::extract(treble);
 if(!vb.valid||!vt.valid||vb.values[8]>=vt.values[8])return 4;
 if(vb.values[9]<0.f||vt.values[9]<0.f)return 5;
 auto invalid=a;invalid.spectral_confidence=.2f;
 if(TrackContentFeatureExtractor::extract(invalid).valid)return 6;
 invalid=a;invalid.band_prominence_db[3]=NAN;
 if(TrackContentFeatureExtractor::extract(invalid).valid)return 7;
 invalid=a;invalid.transition_seconds=999.;
 if(TrackContentFeatureExtractor::extract(invalid).valid)return 8;
 invalid=a;invalid.duration_seconds=INFINITY;
 if(TrackContentFeatureExtractor::extract(invalid).valid)return 9;
 return 0;
}
