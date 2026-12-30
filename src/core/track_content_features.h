#pragma once
/* Versioned deterministic content features for future model-assisted intelligence. */
#include "track_analyzer.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
namespace dsp {
struct TrackContentFeatureVector {
 static constexpr uint32_t kSchemaVersion=1;
 static constexpr std::size_t kFeatureCount=19;
 bool valid=false;
 uint32_t schema_version=kSchemaVersion;
 std::array<float,kFeatureCount> values{};
};
class TrackContentFeatureExtractor {
public:
 static constexpr std::array<const char*,TrackContentFeatureVector::kFeatureCount> feature_names{{
  "band_50_prominence","band_100_prominence","band_200_prominence","band_400_prominence",
  "band_800_prominence","band_1600_prominence","band_3200_prominence","band_6400_prominence",
  "log_spectral_centroid","spectral_flatness","bass_prominence","crest_p90",
  "high_crest_ratio","loudness_range","silence_ratio","section_transition_ratio",
  "true_peak_confidence","required_output_reduction","spectral_confidence"
 }};
 static TrackContentFeatureVector extract(const TrackAnalysisSummary& a) noexcept {
  TrackContentFeatureVector out{};
  if(!std::isfinite(a.duration_seconds)||a.duration_seconds<5.0||
     !std::isfinite(a.active_seconds)||a.active_seconds<3.0||a.active_seconds>a.duration_seconds||
     !fr(a.spectral_confidence,0.f,1.f)||a.spectral_confidence<.5f||
     !fr(a.bass_prominence_db,-144.f,144.f)||!fr(a.crest_p90_db,0.f,36.f)||
     !fr(a.high_crest_seconds_ratio,0.f,1.f)||!fr(a.loudness_range_db,0.f,144.f)||
     !fr(a.true_peak_confidence,0.f,1.f)||!fr(a.required_output_reduction_db,0.f,48.f)||
     !std::isfinite(a.transition_seconds)||a.transition_seconds<0.0||
     a.transition_seconds>a.active_seconds) return out;
  for(float v:a.band_prominence_db)if(!fr(v,-144.f,144.f))return out;
  for(std::size_t i=0;i<8;++i)out.values[i]=clamp01((a.band_prominence_db[i]+24.f)/48.f);
  static constexpr std::array<double,8> centers{{50,100,200,400,800,1600,3200,6400}};
  double arithmetic=0.,log_sum=0.,weighted=0.,total=0.;
  for(std::size_t i=0;i<8;++i){
   const double power=std::pow(10.,static_cast<double>(a.band_prominence_db[i])/10.);
   arithmetic+=power;log_sum+=std::log(std::max(1.e-20,power));
   weighted+=centers[i]*power;total+=power;
  }
  const double centroid=total>0.?weighted/total:50.;
  out.values[8]=clamp01(static_cast<float>(std::log(std::max(50.,std::min(6400.,centroid))/50.)/std::log(128.)));
  out.values[9]=clamp01(static_cast<float>(arithmetic>0.?std::exp(log_sum/8.)/(arithmetic/8.):0.));
  out.values[10]=clamp01((a.bass_prominence_db+24.f)/48.f);
  out.values[11]=clamp01(a.crest_p90_db/36.f);
  out.values[12]=clamp01(a.high_crest_seconds_ratio);
  out.values[13]=clamp01(a.loudness_range_db/36.f);
  out.values[14]=clamp01(static_cast<float>(std::max(0.,a.silence_seconds)/a.duration_seconds));
  out.values[15]=clamp01(static_cast<float>(a.transition_seconds/a.active_seconds));
  out.values[16]=clamp01(a.true_peak_confidence);
  out.values[17]=clamp01(a.required_output_reduction_db/12.f);
  out.values[18]=clamp01(a.spectral_confidence);
  for(float v:out.values)if(!std::isfinite(v))return TrackContentFeatureVector{};
  out.valid=true;return out;
 }
private:
 static bool fr(float v,float lo,float hi)noexcept{return std::isfinite(v)&&v>=lo&&v<=hi;}
 static float clamp01(float v)noexcept{return std::max(0.f,std::min(1.f,v));}
};

/*
 * Schema v2 is additive: schema v1 remains byte-for-byte compatible for
 * existing datasets and model artifacts. The final four values encode
 * bounded 20-60, 60-120, 120-250, and 250-500 Hz band prominence.
 */
struct TrackContentFeatureVectorV2 {
 static constexpr uint32_t kSchemaVersion=2;
 static constexpr std::size_t kFeatureCount=23;
 bool valid=false;
 uint32_t schema_version=kSchemaVersion;
 std::array<float,kFeatureCount> values{};
};
class TrackContentFeatureExtractorV2 {
public:
 static constexpr std::array<const char*,TrackContentFeatureVectorV2::kFeatureCount> feature_names{{
  "band_50_prominence","band_100_prominence","band_200_prominence","band_400_prominence",
  "band_800_prominence","band_1600_prominence","band_3200_prominence","band_6400_prominence",
  "log_spectral_centroid","spectral_flatness","bass_prominence","crest_p90",
  "high_crest_ratio","loudness_range","silence_ratio","section_transition_ratio",
  "true_peak_confidence","required_output_reduction","spectral_confidence",
  "bounded_bass_20_60_prominence","bounded_bass_60_120_prominence",
  "bounded_bass_120_250_prominence","bounded_bass_250_500_prominence"
 }};
 static TrackContentFeatureVectorV2 extract(const TrackAnalysisSummary& a) noexcept {
  TrackContentFeatureVectorV2 out{};
  const auto legacy=TrackContentFeatureExtractor::extract(a);
  if(!legacy.valid) return out;
  for(std::size_t i=0;i<legacy.values.size();++i) out.values[i]=legacy.values[i];
  for(std::size_t i=0;i<a.bounded_bass_band_prominence_db.size();++i) {
   const float value=a.bounded_bass_band_prominence_db[i];
   if(!std::isfinite(value)||value < -144.f||value > 144.f) return TrackContentFeatureVectorV2{};
   out.values[19+i]=std::max(0.f,std::min(1.f,(value+24.f)/48.f));
  }
  out.valid=true;
  return out;
 }
};
} // namespace dsp
