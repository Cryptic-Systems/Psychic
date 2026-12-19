#include "psychoacoustic_temporal_routing.h"
#include <cassert>
#include <cmath>
#include <limits>
using namespace dsp::psychoacoustic::research;
int main(){
 auto r=classify_temporal_relation({0.0,0.1},{0.12,0.2});
 assert(r.relation==TemporalRelation::forward&&std::abs(r.gap_seconds-0.02)<1e-12);
 r=classify_temporal_relation({0.0,0.1},{0.1,0.2});
 assert(r.relation==TemporalRelation::forward&&r.gap_seconds==0.0);
 r=classify_temporal_relation({0.0,0.1},{0.08,0.2});
 assert(r.relation==TemporalRelation::simultaneous&&r.gap_seconds==0.0);
 r=classify_temporal_relation({0.0,0.2},{0.05,0.1});
 assert(r.relation==TemporalRelation::simultaneous);
 r=classify_temporal_relation({0.12,0.2},{0.0,0.1});
 assert(r.relation==TemporalRelation::backward&&std::abs(r.gap_seconds-0.02)<1e-12);
 r=classify_temporal_relation({0.1,0.2},{0.0,0.1});
 assert(r.relation==TemporalRelation::backward&&r.gap_seconds==0.0);
 r=classify_temporal_relation({0.0,0.0},{0.1,0.2});
 assert(r.relation==TemporalRelation::invalid_interval);
 r=classify_temporal_relation({0.0,0.2},{0.1,0.1});
 assert(r.relation==TemporalRelation::invalid_interval);
 r=classify_temporal_relation({0.0,std::numeric_limits<double>::infinity()},{0.2,0.3});
 assert(r.relation==TemporalRelation::invalid_interval);
 const double nan=std::numeric_limits<double>::quiet_NaN();
 r=classify_temporal_relation({0.0,0.1},{nan,0.2});
 assert(r.relation==TemporalRelation::invalid_interval);
 return 0;
}
