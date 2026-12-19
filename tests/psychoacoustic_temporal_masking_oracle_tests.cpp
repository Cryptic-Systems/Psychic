#include "psychoacoustic_temporal_masking_batch.h"
#include <cassert>
#include <cmath>
#include <limits>
#include <cstdio>
#include <cstdlib>
using namespace dsp::psychoacoustic::research;
namespace {
bool near(double a,double b){const double s=1.0+(std::fabs(a)>std::fabs(b)?std::fabs(a):std::fabs(b));return std::fabs(a-b)<=2.0e-12*s;}
// Independent scalar formulae; these deliberately do not call production estimators.
double f_oracle(double p,double d,double g,const ForwardMaskingConfig& c){
 if(g>c.maximum_gap_seconds)return 0.0;
 double lr=p>0.0?std::log(p)-std::log(c.level_reference_power):0.0;
 if(lr<0.0)lr=0.0;
 const double recovery=1.0+c.level_recovery_sensitivity*lr;
 double shape=0.0;
 for(std::size_t i=0;i<c.term_count;++i)shape+=c.terms[i].weight*std::exp(-g/(c.terms[i].time_constant_seconds*recovery));
 const double duration_gain=1.0-c.duration_sensitivity*std::exp(-d/c.duration_time_constant_seconds);
 return p*shape*duration_gain;
}
double b_oracle(double p,double g,const BackwardMaskingConfig& c){
 if(g>c.maximum_lead_seconds)return 0.0;
 double shape=0.0;
 for(std::size_t i=0;i<c.term_count;++i)shape+=c.terms[i].weight*std::exp(-g/c.terms[i].time_constant_seconds);
 return p*shape;
}
void forward_case(double lo,double hi,const TemporalMaskingBatchConfig& c){
 constexpr double p=7.25,d=0.037;
 TemporalMaskingBatchInput in{};in.pair_count=1;in.pairs[0]={p,d,{TemporalUncertaintyRelation::forward,lo,hi}};
 TemporalMaskingBatchResult out{};assert(evaluate_temporal_masking_batch(in,c,out));
 if(lo>c.forward_kernel.maximum_gap_seconds){assert(out.forward_count==0&&out.outside_support_count==1);return;}
 assert(out.status==TemporalMaskingBatchStatus::valid&&out.forward_count==1);
 const double expected_lo=hi>c.forward_kernel.maximum_gap_seconds?0.0:f_oracle(p,d,hi,c.forward_kernel);
 const double expected_hi=f_oracle(p,d,lo,c.forward_kernel);
 assert(near(out.forward.minimum_accumulated_excess_power,expected_lo));
 assert(near(out.forward.maximum_accumulated_excess_power,expected_hi));
 for(unsigned j=0;j<=32;++j){const double fraction=static_cast<double>(j)/32.0;const double g=j==0?lo:(j==32?hi:lo+(hi-lo)*fraction);const double v=f_oracle(p,d,g,c.forward_kernel);if (!(v+2e-12*(1+expected_hi)>=expected_lo)) { std::fprintf(stderr, "forward enclosure lower failure lo=%.17g hi=%.17g g=%.17g v=%.17g lower=%.17g upper=%.17g support=%.17g\n", lo, hi, g, v, expected_lo, expected_hi, c.forward_kernel.maximum_gap_seconds); std::abort(); }if (!(v<=expected_hi+2e-12*(1+expected_hi))) { std::fprintf(stderr, "forward enclosure upper failure lo=%.17g hi=%.17g g=%.17g v=%.17g lower=%.17g upper=%.17g support=%.17g\n", lo, hi, g, v, expected_lo, expected_hi, c.forward_kernel.maximum_gap_seconds); std::abort(); }}
}
void backward_case(double lo,double hi,const TemporalMaskingBatchConfig& c){
 constexpr double p=5.5;
 TemporalMaskingBatchInput in{};in.pair_count=1;in.pairs[0]={p,0.0,{TemporalUncertaintyRelation::backward,lo,hi}};
 TemporalMaskingBatchResult out{};assert(evaluate_temporal_masking_batch(in,c,out));
 if(lo>c.backward_kernel.maximum_lead_seconds){assert(out.backward_count==0&&out.outside_support_count==1);return;}
 assert(out.status==TemporalMaskingBatchStatus::valid&&out.backward_count==1);
 const double expected_lo=hi>c.backward_kernel.maximum_lead_seconds?0.0:b_oracle(p,hi,c.backward_kernel);
 const double expected_hi=b_oracle(p,lo,c.backward_kernel);
 assert(near(out.backward.minimum_accumulated_excess_power,expected_lo));
 assert(near(out.backward.maximum_accumulated_excess_power,expected_hi));
 for(unsigned j=0;j<=32;++j){const double fraction=static_cast<double>(j)/32.0;const double g=j==0?lo:(j==32?hi:lo+(hi-lo)*fraction);const double v=b_oracle(p,g,c.backward_kernel);assert(v+2e-12*(1+expected_hi)>=expected_lo);assert(v<=expected_hi+2e-12*(1+expected_hi));}
}
}
int main(){
 TemporalMaskingBatchConfig c{};
 c.forward_kernel.term_count=3;c.forward_kernel.maximum_gap_seconds=0.2;
 c.forward_kernel.terms[0]={0.42,0.004};c.forward_kernel.terms[1]={0.31,0.019};c.forward_kernel.terms[2]={0.17,0.083};
 c.forward_kernel.duration_sensitivity=0.63;c.forward_kernel.duration_time_constant_seconds=0.028;
 c.forward_kernel.level_recovery_sensitivity=0.22;c.forward_kernel.level_reference_power=1.4;
 c.backward_kernel.term_count=3;c.backward_kernel.maximum_lead_seconds=0.025;
 c.backward_kernel.terms[0]={0.38,0.0015};c.backward_kernel.terms[1]={0.29,0.006};c.backward_kernel.terms[2]={0.21,0.014};
 // Identity accumulation exposes the independent kernel oracle through full batch routing.
 c.forward_accumulation.reference_power=1.0;c.forward_accumulation.exponent=1.0;
 c.backward_accumulation.reference_power=1.0;c.backward_accumulation.exponent=1.0;
 const double fi[][2]={{0,0},{0,0.001},{0.001,0.004},{0.004,0.021},{0.018,0.071},{0.12,0.2},{0.19,0.205},{0.201,0.24}};
 for(const auto& x:fi)forward_case(x[0],x[1],c);
 const double bi[][2]={{0,0},{0,0.0005},{0.0005,0.003},{0.002,0.009},{0.008,0.018},{0.02,0.025},{0.024,0.027},{0.026,0.03}};
 for(const auto& x:bi)backward_case(x[0],x[1],c);

 // Deterministic parameter sweep: vary independent kernel time scales,
 // mixture weights, duration gain, and level recovery while retaining
 // non-negative kernels and a valid total weight below one.
 for(unsigned k=0;k<6;++k){
  const double q=static_cast<double>(k);
  c.forward_kernel.terms[0]={0.12+0.01*q,0.002+0.001*q};
  c.forward_kernel.terms[1]={0.23,0.012+0.003*q};
  c.forward_kernel.terms[2]={0.31-0.01*q,0.055+0.006*q};
  c.forward_kernel.duration_sensitivity=0.15*q;
  c.forward_kernel.duration_time_constant_seconds=0.012+0.008*q;
  c.forward_kernel.level_recovery_sensitivity=0.08*q;
  c.forward_kernel.level_reference_power=0.4+0.35*q;
  c.forward_kernel.maximum_gap_seconds=0.16+0.01*q;
  c.backward_kernel.terms[0]={0.14+0.01*q,0.001+0.0004*q};
  c.backward_kernel.terms[1]={0.22,0.004+0.001*q};
  c.backward_kernel.terms[2]={0.30-0.01*q,0.011+0.001*q};
  c.backward_kernel.maximum_lead_seconds=0.018+0.001*q;
  forward_case(0.0002*q,0.003+0.004*q,c);
  forward_case(0.045+0.01*q,0.09+0.012*q,c);
  forward_case(c.forward_kernel.maximum_gap_seconds-0.003,
               c.forward_kernel.maximum_gap_seconds+0.004,c);
  backward_case(0.0001*q,0.001+0.001*q,c);
  backward_case(0.004+0.001*q,0.012+0.001*q,c);
  backward_case(c.backward_kernel.maximum_lead_seconds-0.002,
                c.backward_kernel.maximum_lead_seconds+0.003,c);

  // Exhaustive ordered timing-envelope grid, including degenerate intervals,
  // exact support endpoints, and intervals crossing/beyond finite support.
  // Each helper compares batch bounds with independent scalar equations and
  // samples 33 interior points to verify enclosure.
  for (unsigned lo_index = 0; lo_index <= 12; ++lo_index) {
   const double lo = c.forward_kernel.maximum_gap_seconds *
       (static_cast<double>(lo_index) / 10.0);
   for (unsigned hi_index = lo_index; hi_index <= 12; ++hi_index) {
    const double hi = c.forward_kernel.maximum_gap_seconds *
        (static_cast<double>(hi_index) / 10.0);
    forward_case(lo, hi, c);
   }
  }
  for (unsigned lo_index = 0; lo_index <= 12; ++lo_index) {
   const double lo = c.backward_kernel.maximum_lead_seconds *
       (static_cast<double>(lo_index) / 10.0);
   for (unsigned hi_index = lo_index; hi_index <= 12; ++hi_index) {
    const double hi = c.backward_kernel.maximum_lead_seconds *
        (static_cast<double>(hi_index) / 10.0);
    backward_case(lo, hi, c);
   }
  }
 }

 // Dense monotonicity sweeps across masker power and duration. These assert
 // properties of the candidate equations only, not perceptual calibration.
 const double powers[] = {0.0, 0.01, 0.5, 3.0, 40.0};
 const double durations[] = {0.0, 0.001, 0.04, 0.5};
 for (double power : powers) {
  for (double duration : durations) {
   double previous_forward = std::numeric_limits<double>::infinity();
   for (unsigned sample = 0; sample <= 256; ++sample) {
    const double gap = c.forward_kernel.maximum_gap_seconds *
        (static_cast<double>(sample) / 256.0);
    ForwardMaskingEstimate estimate{};
    assert(estimate_forward_masking(
        ForwardMaskingInput{power, gap, duration},
        c.forward_kernel, estimate));
    assert(estimate.status == ForwardMaskingStatus::valid);
    assert(std::isfinite(estimate.excess_masking_power));
    assert(estimate.excess_masking_power <= previous_forward +
        2.0e-12 * (1.0 + previous_forward));
    previous_forward = estimate.excess_masking_power;
   }
   double previous_backward = std::numeric_limits<double>::infinity();
   for (unsigned sample = 0; sample <= 256; ++sample) {
    const double gap = c.backward_kernel.maximum_lead_seconds *
        (static_cast<double>(sample) / 256.0);
    BackwardMaskingEstimate estimate{};
    assert(estimate_backward_masking(
        BackwardMaskingInput{power, gap}, c.backward_kernel, estimate));
    assert(estimate.status == BackwardMaskingStatus::valid);
    assert(std::isfinite(estimate.excess_masking_power));
    assert(estimate.excess_masking_power <= previous_backward +
        2.0e-12 * (1.0 + previous_backward));
    previous_backward = estimate.excess_masking_power;
   }
  }
 }

 // The finite-support convention is inclusive at the boundary: exactly
 // support is still evaluated; the next representable larger gap is outside.
 const double f_support = c.forward_kernel.maximum_gap_seconds;
 const double f_below = std::nextafter(f_support, 0.0);
 const double f_above = std::nextafter(
     f_support, std::numeric_limits<double>::infinity());
 ForwardMaskingEstimate f_at{}, f_after{};
 assert(estimate_forward_masking(
     ForwardMaskingInput{2.0, f_support, 0.03}, c.forward_kernel, f_at));
 assert(f_at.status == ForwardMaskingStatus::valid);
 assert(estimate_forward_masking(
     ForwardMaskingInput{2.0, f_above, 0.03}, c.forward_kernel, f_after));
 assert(f_after.status == ForwardMaskingStatus::outside_support);
 forward_case(f_support, f_support, c);
 forward_case(f_below, f_support, c);
 forward_case(f_support, f_above, c);
 forward_case(f_above, std::nextafter(
     f_above, std::numeric_limits<double>::infinity()), c);

 const double b_support = c.backward_kernel.maximum_lead_seconds;
 const double b_below = std::nextafter(b_support, 0.0);
 const double b_above = std::nextafter(
     b_support, std::numeric_limits<double>::infinity());
 BackwardMaskingEstimate b_at{}, b_after{};
 assert(estimate_backward_masking(
     BackwardMaskingInput{2.0, b_support}, c.backward_kernel, b_at));
 assert(b_at.status == BackwardMaskingStatus::valid);
 assert(estimate_backward_masking(
     BackwardMaskingInput{2.0, b_above}, c.backward_kernel, b_after));
 assert(b_after.status == BackwardMaskingStatus::outside_support);
 backward_case(b_support, b_support, c);
 backward_case(b_below, b_support, c);
 backward_case(b_support, b_above, c);
 backward_case(b_above, std::nextafter(
     b_above, std::numeric_limits<double>::infinity()), c);


 // A wholly out-of-support timing envelope must not hide an invalid kernel.
 // The scalar estimators validate the complete configuration before returning
 // outside_support; the bounds and dispatch layers must preserve that contract.
 {
  TemporalUncertaintyResult forward_outside{
      TemporalUncertaintyRelation::forward,
      c.forward_kernel.maximum_gap_seconds * 1.1,
      c.forward_kernel.maximum_gap_seconds * 1.2};
  ForwardMaskingConfig malformed_forward = c.forward_kernel;
  malformed_forward.terms[0].weight = 1.0;
  ForwardMaskingBounds forward_bounds{};
  assert(!estimate_forward_masking_bounds(
      1.0, 0.02, forward_outside, malformed_forward, forward_bounds));
  assert(forward_bounds.status == ForwardMaskingBoundsStatus::invalid_input);
  TemporalMaskingEvaluation forward_dispatch{};
  assert(!evaluate_temporal_masking(
      1.0, 0.02, forward_outside, malformed_forward,
      c.backward_kernel, forward_dispatch));
  assert(forward_dispatch.status == TemporalMaskingDispatchStatus::invalid_input);

  TemporalUncertaintyResult backward_outside{
      TemporalUncertaintyRelation::backward,
      c.backward_kernel.maximum_lead_seconds * 1.1,
      c.backward_kernel.maximum_lead_seconds * 1.2};
  BackwardMaskingConfig malformed_backward = c.backward_kernel;
  malformed_backward.terms[0].weight = 1.0;
  BackwardMaskingBounds backward_bounds{};
  assert(!estimate_backward_masking_bounds(
      1.0, backward_outside, malformed_backward, backward_bounds));
  assert(backward_bounds.status == BackwardMaskingBoundsStatus::invalid_input);
  TemporalMaskingEvaluation backward_dispatch{};
  assert(!evaluate_temporal_masking(
      1.0, 0.0, backward_outside, c.forward_kernel,
      malformed_backward, backward_dispatch));
  assert(backward_dispatch.status == TemporalMaskingDispatchStatus::invalid_input);
 }
 return 0;
}
