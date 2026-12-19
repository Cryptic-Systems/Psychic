#include "dsp_engine.h"

#include <cmath>
#include <cstdio>
#include <vector>

static int fail(int n) {
    std::fprintf(stderr, "track_scan_eq_plan_c_api_tests failure at check %d\\n", n);
    return n;
}

static DspAdaptiveEqRequest request_for(uint32_t device) {
    DspAdaptiveEqRequest r{};
    r.detected_device_kind = device;
    r.detection_confidence = 0.95f;
    r.mode = DSP_ADAPTIVE_EQ_MAXIMUM_TREBLE;
    r.available_headroom_db = 5.f;
    r.safety_margin_db = 1.f;
    r.enabled = 1;
    return r;
}

int main() {
    DspAdaptiveEqPlan plan{};
    DspAdaptiveEqRequest request = request_for(DSP_OUTPUT_DEVICE_WIRED_HEADPHONES);
    if (dsp_track_scan_build_adaptive_eq_plan(nullptr, &request, &plan) !=
        DSP_ERR_INVALID_ARG) return fail(1);

    DspTrackScanSession* scan = dsp_track_scan_create();
    if (!scan) return fail(2);
    if (dsp_track_scan_begin(scan, 6.0) != DSP_OK) return fail(3);
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) !=
        DSP_ERR_INVALID_ARG) return fail(4); // no plan from partial scan

    constexpr int channels = 2, block_frames = 512, total_frames = 48000 * 6;
    std::vector<float> block(block_frames * channels);
    for (int processed = 0; processed < total_frames;) {
        const int frames = (processed + block_frames <= total_frames)
            ? block_frames : total_frames - processed;
        for (int i = 0; i < frames; ++i) {
            const double t = static_cast<double>(processed + i) / 48000.0;
            const float x = static_cast<float>(
                0.10 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * t) +
                0.035 * std::sin(2.0 * 3.14159265358979323846 * 1200.0 * t) +
                0.012 * std::sin(2.0 * 3.14159265358979323846 * 5000.0 * t));
            block[i * 2] = x;
            block[i * 2 + 1] = x;
        }
        if (dsp_track_scan_add_audio_block(scan, block.data(), frames,
                channels, 48000.0) != DSP_OK) return fail(5);
        processed += frames;
    }
    if (dsp_track_scan_finalize(scan) != DSP_OK) return fail(6);
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) != DSP_OK ||
        !plan.valid || plan.band_count != DSP_EQ_MAX_BANDS) return fail(7);
    if (plan.center_hz[0] != 20.f || plan.center_hz[30] != 20000.f)
        return fail(8);
    if (!(plan.gain_db[25] > 0.f) ||
        plan.positive_gain_sum_db > plan.available_boost_budget_db + 1e-4f)
        return fail(9);

    // The unknown-device policy must not authorise positive gain.
    request = request_for(DSP_OUTPUT_DEVICE_UNKNOWN);
    request.detection_confidence = 0.f;
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) != DSP_OK ||
        (plan.status & DSP_ADAPTIVE_EQ_UNKNOWN_OUTPUT) == 0) return fail(10);
    for (float gain : plan.gain_db)
        if (gain > 1e-6f) return fail(11);

    // Phone speakers receive their much tighter bass and total-boost ceiling.
    request = request_for(DSP_OUTPUT_DEVICE_PHONE_SPEAKER);
    request.mode = DSP_ADAPTIVE_EQ_MAXIMUM_BASS;
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) != DSP_OK ||
        plan.positive_gain_sum_db > 1.0001f) return fail(12);

    // A route-mismatched calibration is rejected and contributes no correction.
    request = request_for(DSP_OUTPUT_DEVICE_WIRED_HEADPHONES);
    request.route_identity = 101;
    request.calibration.valid = 1;
    request.calibration.measurement_count = 5;
    request.calibration.confidence = 0.9f;
    request.calibration.route_identity = 202;
    for (int i = 0; i < 8; ++i) request.calibration.correction_db[i] = 2.f;
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) != DSP_OK ||
        (plan.status & DSP_ADAPTIVE_EQ_CALIBRATION_REJECTED) == 0)
        return fail(13);

    // Explicit preference input shapes the plan while respecting budget.
    request = request_for(DSP_OUTPUT_DEVICE_WIRED_HEADPHONES);
    request.mode = DSP_ADAPTIVE_EQ_BALANCED;
    DspAdaptiveEqPlan neutral_preference_plan{};
    if (dsp_track_scan_build_adaptive_eq_plan(
            scan, &request, &neutral_preference_plan) != DSP_OK)
        return fail(20);
    request.listener_preferences.bass_db = 1.f;
    request.listener_preferences.treble_db = -1.f;
    request.listener_preferences.confidence = 0.8f;
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) != DSP_OK ||
        !plan.valid || plan.positive_gain_sum_db >
            plan.available_boost_budget_db + 1e-4f) return fail(14);
    if (!(plan.gain_db[7] > neutral_preference_plan.gain_db[7]) ||
        !(plan.gain_db[25] < neutral_preference_plan.gain_db[25]))
        return fail(21);

    // Invalid enum/boolean inputs are rejected.
    request.mode = static_cast<DspAdaptiveEqMode>(99);
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) !=
        DSP_ERR_INVALID_ARG) return fail(15);
    request.mode = DSP_ADAPTIVE_EQ_BALANCED;
    request.enabled = 2;
    if (dsp_track_scan_build_adaptive_eq_plan(scan, &request, &plan) !=
        DSP_ERR_INVALID_ARG) return fail(16);

    // The autonomous API builds and applies a completed scan in one host call,
    // while preserving the separate manual EQ bank.
    DspConfig config{};
    config.sample_rate = 48000;
    config.channels = 2;
    config.max_block = 512;
    config.enable_eq = 1;
    DspEngine* engine = dsp_create(&config);
    if (!engine) return fail(17);
    request = request_for(DSP_OUTPUT_DEVICE_WIRED_HEADPHONES);
    request.mode = DSP_ADAPTIVE_EQ_MAXIMUM_TREBLE;
    if (dsp_track_scan_build_and_apply_adaptive_eq_plan(
            engine, scan, &request, &plan) != DSP_OK ||
        !plan.valid || !dsp_adaptive_eq_is_enabled(engine)) return fail(18);

    // Disabling Psychic clears its adaptive bank and disables it.
    request.enabled = 0;
    if (dsp_track_scan_build_and_apply_adaptive_eq_plan(
            engine, scan, &request, &plan) != DSP_OK ||
        dsp_adaptive_eq_is_enabled(engine)) return fail(19);
    dsp_destroy(engine);
    dsp_track_scan_destroy(scan);
    return 0;
}
