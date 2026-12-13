#include "core/adaptive_eq_planner.h"

#include <cmath>
#include <cstdio>
#include <limits>

using namespace dsp;

static TrackAnalysisSummary balanced_analysis() {
    TrackAnalysisSummary a{};
    a.spectral_confidence = 1.f;
    a.required_sample_peak_reduction_db = 0.f;
    a.band_prominence_db.fill(0.f);
    a.band_rms_db.fill(-20.f);
    return a;
}

static OutputDeviceProfile headphone_profile() {
    OutputDeviceRequest request{};
    request.detected_kind = OutputDeviceKind::WiredHeadphones;
    request.detection_confidence = 0.95f;
    return OutputDeviceIntelligence::resolve(request);
}

static int fail(int n) {
    std::fprintf(stderr, "adaptive_eq_planner_tests failure at check %d\n", n);
    return n;
}

int main() {
    AdaptiveEqRequest request{};
    request.analysis = balanced_analysis();
    request.device = headphone_profile();
    request.available_headroom_db = 5.f;
    request.safety_margin_db = 1.f;

    auto balanced = AdaptiveEqPlanner::plan(request);
    if (!balanced.valid || balanced.band_count != 31) return fail(1);
    if (balanced.center_hz[0] != 20.f || balanced.center_hz[30] != 20000.f)
        return fail(2);
    for (float gain : balanced.gain_db)
        if (std::fabs(gain) > 1e-5f) return fail(3);

    // Mode priorities target the existing 31 EQ centers rather than fixed
    // 8-band output. The device and safety budgets still cap total gain.
    request.mode = AdaptiveEqMode::MaximumBass;
    auto bass = AdaptiveEqPlanner::plan(request);
    if (!(bass.gain_db[7] > 0.f)) return fail(4); // 100 Hz
    if (!(bass.gain_db[17] < 0.f)) return fail(5); // non-focus bands are cut
    if (bass.positive_gain_sum_db > 3.0001f) return fail(6);

    // Mode contours remain meaningfully distinct when boost headroom is zero:
    // the planner uses bounded cuts for relative tonal shaping, not unsafe gain.
    request.available_headroom_db = 0.f;
    auto bass_no_boost = AdaptiveEqPlanner::plan(request);
    request.mode = AdaptiveEqMode::MaximumMids;
    auto mids_no_boost = AdaptiveEqPlanner::plan(request);
    request.mode = AdaptiveEqMode::MaximumTreble;
    auto treble_no_boost = AdaptiveEqPlanner::plan(request);
    request.mode = AdaptiveEqMode::MaximumLoudness;
    auto loudness_no_boost = AdaptiveEqPlanner::plan(request);
    if (bass_no_boost.positive_gain_sum_db != 0.f ||
        mids_no_boost.positive_gain_sum_db != 0.f ||
        treble_no_boost.positive_gain_sum_db != 0.f ||
        loudness_no_boost.positive_gain_sum_db != 0.f) return fail(25);
    if (!(bass_no_boost.gain_db[17] < 0.f) ||
        !(mids_no_boost.gain_db[7] < 0.f) ||
        !(treble_no_boost.gain_db[17] < 0.f) ||
        !(loudness_no_boost.gain_db[17] < 0.f)) return fail(26);
    if (bass_no_boost.gain_db == mids_no_boost.gain_db ||
        mids_no_boost.gain_db == treble_no_boost.gain_db ||
        treble_no_boost.gain_db == loudness_no_boost.gain_db) return fail(27);
    request.available_headroom_db = 5.f;
    request.mode = AdaptiveEqMode::MaximumBass;

    request.mode = AdaptiveEqMode::MaximumMids;
    auto mids = AdaptiveEqPlanner::plan(request);
    if (!(mids.gain_db[17] > 0.f) || !(mids.gain_db[7] < 0.f))
        return fail(7);

    request.mode = AdaptiveEqMode::MaximumTreble;
    auto treble = AdaptiveEqPlanner::plan(request);
    if (!(treble.gain_db[25] > 0.f) || !(treble.gain_db[17] < 0.f))
        return fail(8);

    // Unknown route is conservative: it can never authorise positive gain.
    request.device = OutputDeviceIntelligence::resolve(OutputDeviceRequest{});
    auto unknown = AdaptiveEqPlanner::plan(request);
    if (!unknown.valid || (unknown.status & kAdaptiveEqUnknownOutput) == 0)
        return fail(9);
    for (float gain : unknown.gain_db)
        if (gain > 1e-6f) return fail(10);

    // Manual route profile with a measured correction uses calibration only
    // after confidence and all eight values pass validation.
    request.device = headphone_profile();
    request.device.acoustically_calibrated = true;
    request.device.route_identity = 0xA11CEu;
    request.device.calibration_route_identity = 0xA11CEu;
    request.device.calibration_confidence = 0.8f;
    request.device.acoustic_correction_db.fill(2.f);
    request.mode = AdaptiveEqMode::Balanced;
    auto calibrated = AdaptiveEqPlanner::plan(request);
    if (!calibrated.valid || calibrated.positive_gain_sum_db > 3.0001f)
        return fail(11);
    if (!(calibrated.gain_db[17] > 0.f)) return fail(12);

    // A profile from a different route must not leak into the new output.
    request.device.route_identity = 0xBEEFu;
    auto stale_route = AdaptiveEqPlanner::plan(request);
    if ((stale_route.status & kAdaptiveEqCalibrationRejected) == 0)
        return fail(23);
    if (stale_route.gain_db[17] != 0.f) return fail(24);
    request.device.route_identity = 0xA11CEu;

    request.device.acoustic_correction_db[2] =
        std::numeric_limits<float>::quiet_NaN();
    auto rejected_calibration = AdaptiveEqPlanner::plan(request);
    if ((rejected_calibration.status & kAdaptiveEqCalibrationRejected) == 0)
        return fail(13);

    // Track peak reduction is reserved before EQ boost is authorised.
    request.device = headphone_profile();
    request.analysis.required_sample_peak_reduction_db = 2.f;
    request.available_headroom_db = 2.5f;
    auto no_headroom = AdaptiveEqPlanner::plan(request);
    if ((no_headroom.status & kAdaptiveEqNoHeadroom) == 0 ||
        no_headroom.positive_gain_sum_db > 1e-5f) return fail(14);

    // Oversampled/inter-sample reduction is reserved even when sample peak
    // alone would leave a positive boost allowance.
    request.analysis = balanced_analysis();
    request.analysis.required_true_peak_reduction_db = 2.5f;
    request.available_headroom_db = 3.f;
    auto true_peak_reserved = AdaptiveEqPlanner::plan(request);
    if ((true_peak_reserved.status & kAdaptiveEqNoHeadroom) == 0 ||
        true_peak_reserved.positive_gain_sum_db > 1e-5f) return fail(19);

    // Low-confidence analysis and malformed data fail closed.
    request.analysis = balanced_analysis();
    request.analysis.spectral_confidence = 0.2f;
    auto low_confidence = AdaptiveEqPlanner::plan(request);
    if (low_confidence.valid) return fail(15);
    request.analysis = balanced_analysis();
    request.analysis.band_prominence_db[0] =
        std::numeric_limits<float>::infinity();
    auto malformed = AdaptiveEqPlanner::plan(request);
    if (malformed.valid) return fail(16);

    // Explicit listener preferences shape the adaptive plan, but the
    // existing headroom/device budget still caps all positive gain.
    request.analysis = balanced_analysis();
    request.available_headroom_db = 5.f;
    request.mode = AdaptiveEqMode::Balanced;
    request.listener_preferences = ListenerPreferenceProfile{};
    request.listener_preferences.bass_db = 1.f;
    request.listener_preferences.mids_db = 0.f;
    request.listener_preferences.treble_db = -1.f;
    auto preference_plan = AdaptiveEqPlanner::plan(request);
    if (!preference_plan.valid || !(preference_plan.gain_db[7] > 0.f) ||
        !(preference_plan.gain_db[25] < 0.f)) return fail(20);
    if (preference_plan.positive_gain_sum_db >
        preference_plan.available_boost_budget_db + 1e-4f) return fail(21);

    // Negative listener preferences remain effective even when boost is
    // unavailable; positive preferences are still bounded by the allocator.
    request.available_headroom_db = 0.f;
    auto preference_without_boost = AdaptiveEqPlanner::plan(request);
    if (preference_without_boost.positive_gain_sum_db != 0.f ||
        !(preference_without_boost.gain_db[25] < 0.f)) return fail(28);
    request.available_headroom_db = 5.f;

    // A malformed restored profile is ignored and explicitly reported.
    request.listener_preferences.bass_db =
        std::numeric_limits<float>::quiet_NaN();
    auto rejected_preferences = AdaptiveEqPlanner::plan(request);
    if ((rejected_preferences.status & kAdaptiveEqPreferenceRejected) == 0)
        return fail(22);
    request.listener_preferences = ListenerPreferenceProfile{};

    // Disabling the adaptive layer returns a valid flat plan.
    request.enabled = false;
    auto disabled = AdaptiveEqPlanner::plan(request);
    if (!disabled.valid) return fail(17);
    for (float gain : disabled.gain_db)
        if (gain != 0.f) return fail(18);

    return 0;
}
