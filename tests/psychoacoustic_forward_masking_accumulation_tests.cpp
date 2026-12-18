#include "psychoacoustic_forward_masking.h"
#include "psychoacoustic_forward_masking_accumulation.h"
#include <cassert>
#include <cmath>
#include <limits>
using namespace dsp::psychoacoustic::research;
namespace {
double compress_oracle(double x,double r,double e){return x==0.0?0.0:r*std::pow(x/r,e);}
double sum_then(const double* x,std::size_t n,double r,double e){double s=0;for(std::size_t i=0;i<n;++i)s+=x[i];return compress_oracle(s,r,e);}
double then_sum(const double* x,std::size_t n,double r,double e){double s=0;for(std::size_t i=0;i<n;++i)s+=compress_oracle(x[i],r,e);return s;}
}
int main(){
 ForwardMaskingConfig temporal{}; temporal.term_count=2u;temporal.maximum_gap_seconds=0.1;
 temporal.terms[0]={0.6,0.015};temporal.terms[1]={0.25,0.055};
 const ForwardMaskingInput maskers[]={{2.0,0.002,0.01},{1.5,0.015,0.04},{0.75,0.06,0.1},{4.0,0.101,0.02}};
 double values[4]{};std::size_t count=0;
 for(const auto& m:maskers){ForwardMaskingEstimate e{};assert(estimate_forward_masking(m,temporal,e));
  if(e.status==ForwardMaskingStatus::valid)values[count++]=e.excess_masking_power;
  else assert(e.status==ForwardMaskingStatus::outside_support);}
 assert(count==3u);
 ForwardMaskingAccumulationInput input{};input.contribution_count=count;
 for(std::size_t i=0;i<count;++i)input.contributions[i]=values[i];
 const double reference=1.25,exponent=0.65;
 ForwardMaskingAccumulationConfig cfg{ForwardMaskingAccumulationOrder::sum_then_compress,reference,exponent};
 ForwardMaskingAccumulationEstimate out{};assert(accumulate_forward_maskers(input,cfg,out));
 assert(out.status==ForwardMaskingAccumulationStatus::valid);
 const double a=sum_then(values,count,reference,exponent);
 assert(std::abs(out.accumulated_excess_power-a)<1e-12);
 cfg.order=ForwardMaskingAccumulationOrder::compress_then_sum;assert(accumulate_forward_maskers(input,cfg,out));
 const double b=then_sum(values,count,reference,exponent);
 assert(std::abs(out.accumulated_excess_power-b)<1e-12);assert(std::abs(a-b)>1e-6);
 cfg.exponent=1.0;double linear=0;for(std::size_t i=0;i<count;++i)linear+=values[i];
 assert(accumulate_forward_maskers(input,cfg,out));assert(std::abs(out.accumulated_excess_power-linear)<1e-12);
 cfg.order=ForwardMaskingAccumulationOrder::sum_then_compress;
 assert(accumulate_forward_maskers(input,cfg,out));assert(std::abs(out.accumulated_excess_power-linear)<1e-12);
 ForwardMaskingAccumulationInput permuted=input;permuted.contributions[0]=input.contributions[2];permuted.contributions[2]=input.contributions[0];
 cfg.exponent=exponent;cfg.order=ForwardMaskingAccumulationOrder::compress_then_sum;
 ForwardMaskingAccumulationEstimate permuted_out{};assert(accumulate_forward_maskers(input,cfg,out));
 assert(accumulate_forward_maskers(permuted,cfg,permuted_out));
 assert(std::abs(out.accumulated_excess_power-permuted_out.accumulated_excess_power)<1e-12);
 ForwardMaskingAccumulationInput zeros{};zeros.contribution_count=2u;
 assert(accumulate_forward_maskers(zeros,cfg,out));assert(out.accumulated_excess_power==0.0);
 zeros.contributions[0]=-1.0;assert(!accumulate_forward_maskers(zeros,cfg,out));
 assert(out.status==ForwardMaskingAccumulationStatus::invalid_input);
 cfg.reference_power=0.0;assert(!accumulate_forward_maskers(input,cfg,out));
 cfg.reference_power=1.0;cfg.exponent=0.0;assert(!accumulate_forward_maskers(input,cfg,out));
 cfg.exponent=1.0;cfg.order=static_cast<ForwardMaskingAccumulationOrder>(99);
 assert(!accumulate_forward_maskers(input,cfg,out));
 ForwardMaskingAccumulationInput huge{};huge.contribution_count=2u;
 huge.contributions[0]=std::numeric_limits<double>::max();huge.contributions[1]=std::numeric_limits<double>::max();
 cfg.order=ForwardMaskingAccumulationOrder::sum_then_compress;cfg.exponent=0.5;
 assert(!accumulate_forward_maskers(huge,cfg,out));
 assert(out.status==ForwardMaskingAccumulationStatus::numerical_failure);
 return 0;
}
