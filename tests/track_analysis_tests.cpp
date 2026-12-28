#include "core/track_analyzer.h"
#include "core/adaptive_controller.h"

#include <cmath>

int main() {
    dsp::AdaptiveTrackAnalyzer analyzer;
    // Two contiguous programme sections (11 s quiet, then 9 s loud).
    for (int i = 0; i < 1100; ++i)
        analyzer.add_block(-30.f, -12.f, -35.f, 0.01);
    for (int i = 0; i < 900; ++i)
        analyzer.add_block(-12.f, -1.f, -17.f, 0.01,
            i < 100 ? dsp::kSectionRising : 0u,
            i < 100 ? 0.8f : 0.f);
    // A single isolated high peak must affect peak/crest diagnostics without
    // materially moving the time-weighted loudness distribution.
    analyzer.add_block(-24.f, -0.5f, -30.f, 0.01);
    for (int i = 0; i < 100; ++i)
        analyzer.add_block(-120.f, -120.f, -120.f, 0.01);

    const auto result = analyzer.summary();
    if (std::fabs(result.duration_seconds - 21.01) > 1.0e-6) return 1;
    if (std::fabs(result.active_seconds - 20.01) > 1.0e-6) return 2;
    if (std::fabs(result.silence_seconds - 1.0) > 1.0e-6) return 3;
    if (result.integrated_rms_db < -16.f || result.integrated_rms_db > -14.f) return 4;
    if (result.loudness_p10_db > -29.f || result.loudness_p10_db < -31.f) return 5;
    if (result.loudness_p50_db > -29.f || result.loudness_p50_db < -31.f) return 6;
    if (result.loudness_p95_db > -11.f || result.loudness_p95_db < -13.f) return 7;
    if (result.loudness_range_db < 16.f || result.loudness_range_db > 20.f) return 8;
    if (result.sample_peak_db > -0.4f || result.sample_peak_db < -0.6f) return 9;
    if (result.max_crest_db < 23.f) return 10;
    if (result.crest_p90_db < 17.f || result.crest_p90_db > 19.f) return 16;
    if (result.high_crest_seconds_ratio < 0.54f || result.high_crest_seconds_ratio > 0.56f) return 17;
    if (result.rising_seconds < 0.99 || result.transition_seconds < 0.99) return 11;
    if (result.transition_seconds > result.active_seconds) return 18;
    if (result.bass_prominence_db > -3.f || result.bass_prominence_db < -8.f) return 12;

    // A confident transition detector state during silence must not add
    // transition time to the active-programme feature denominator.
    dsp::AdaptiveTrackAnalyzer silence_transition;
    silence_transition.add_block(-120.f, -120.f, -120.f, 1.25,
                                 dsp::kSectionRising, 0.95f);
    const auto silent_result = silence_transition.summary();
    if (silent_result.active_seconds != 0.0 ||
        silent_result.transition_seconds != 0.0 ||
        silent_result.rising_seconds != 0.0) return 19;

    analyzer.reset();
    const auto empty = analyzer.summary();
    if (empty.active_seconds != 0.0 || empty.integrated_rms_db != -120.f) return 13;

    // Invalid/zero-duration observations are ignored; non-finite levels are
    // sanitized instead of contaminating a whole-track result.
    analyzer.add_block(0.f, 0.f, 0.f, 0.0);
    analyzer.add_block(NAN, INFINITY, NAN, 0.1);
    const auto sanitized = analyzer.summary();
    if (sanitized.duration_seconds < 0.099 ||
        sanitized.duration_seconds > 0.101) return 14;
    if (!std::isfinite(sanitized.integrated_rms_db) ||
        !std::isfinite(sanitized.sample_peak_db)) return 15;
    return 0;
}
