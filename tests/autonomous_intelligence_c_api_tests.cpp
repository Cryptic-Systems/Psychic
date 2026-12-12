#include "dsp_engine.h"
#include <cmath>
#include <cstdio>
#include <vector>

static int fail(int n) {
    std::fprintf(stderr, "autonomous_intelligence_c_api_tests failure at %d\n", n);
    return n;
}

int main() {
    if (dsp_autonomous_intelligence_decide(nullptr, nullptr, nullptr) != DSP_ERR_INVALID_ARG ||
        dsp_apply_autonomous_intelligence_decision(nullptr, nullptr) != DSP_ERR_INVALID_ARG)
        return fail(1);

    DspOutputRouteEvidence evidence{};
    evidence.host_form_factor = DSP_HOST_FORM_FACTOR_PHONE;
    evidence.transport = DSP_ROUTE_TRANSPORT_BUILT_IN;
    evidence.usage = DSP_ROUTE_USAGE_MEDIA;
    evidence.output_is_sink = 1;
    evidence.has_media_capability = 1;
    evidence.route_identity = 321;
    DspOutputRouteProfile device{};
    if (dsp_classify_output_route(&evidence, &device) != DSP_OK ||
        device.kind != DSP_OUTPUT_DEVICE_PHONE_SPEAKER)
        return fail(2);

    DspTrackScanSession* scan = dsp_track_scan_create();
    if (!scan || dsp_track_scan_begin(scan, 10.0) != DSP_OK)
        return fail(3);
    constexpr int channels = 2;
    constexpr int block_frames = 512;
    constexpr int total_frames = 48000 * 10;
    std::vector<float> block(block_frames * channels);
    int processed = 0;
    while (processed < total_frames) {
        const int frames = (processed + block_frames <= total_frames)
            ? block_frames : total_frames - processed;
        for (int i = 0; i < frames; ++i) {
            const double t = static_cast<double>(processed + i) / 48000.0;
            const float x = static_cast<float>(
                0.12 * std::sin(2.0 * 3.14159265358979323846 * 58.0 * t) +
                0.025 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * t) +
                0.01 * std::sin(2.0 * 3.14159265358979323846 * 3200.0 * t));
            block[i * 2] = x;
            block[i * 2 + 1] = x;
        }
        if (dsp_track_scan_add_audio_block(scan, block.data(),
                static_cast<size_t>(frames), channels, 48000.0) != DSP_OK) {
            dsp_track_scan_destroy(scan);
            return fail(4);
        }
        processed += frames;
    }
    if (dsp_track_scan_finalize(scan) != DSP_OK) {
        dsp_track_scan_destroy(scan);
        return fail(5);
    }

    DspAutonomousIntelligenceRequest request{};
    request.device = device;
    request.route_identity = 321;
    request.eq_mode = DSP_ADAPTIVE_EQ_BALANCED;
    request.custom_priority[0] = request.custom_priority[1] =
        request.custom_priority[2] = 0.5f;
    request.requested_headroom_db[0] = 2.f;
    request.requested_headroom_db[1] = 2.f;
    request.requested_headroom_db[2] = 1.f;
    request.requested_headroom_db[3] = 1.f;
    for (int i = 0; i < 4; ++i) request.headroom_weight[i] = 1.f;
    request.available_headroom_db = 8.f;
    request.safety_margin_db = 1.f;
    request.output_low_frequency_capability = 0.35f;
    request.listener_preferences.confidence = 0.f;
    request.adaptive_eq_enabled = 1;
    request.enable_auto_bass = 1;
    DspAutonomousIntelligenceDecision decision{};
    if (dsp_autonomous_intelligence_decide(scan, &request, &decision) != DSP_OK ||
        !decision.valid || !decision.adaptive_eq.valid ||
        decision.adaptive_eq.band_count != DSP_EQ_MAX_BANDS ||
        decision.route_identity != 321)
        return fail(6);

    float grant_total = 0.f;
    for (float grant : decision.granted_headroom_db) {
        if (!std::isfinite(grant) || grant < 0.f) return fail(7);
        grant_total += grant;
    }
    if (grant_total > decision.total_available_headroom_db -
        decision.reserved_peak_reduction_db -
        decision.reserved_safety_margin_db + 1.0e-3f)
        return fail(8);


    // Accepted model evidence may change the bass character only above the
    // hard confidence floor; low confidence and abstention retain heuristic.
    request.model_bass_character_valid = 1;
    request.model_bass_character_accepted = 1;
    request.track_generation = 55;
    request.model_assessment_generation = 55;
    request.model_bass_character = DSP_BASS_CHARACTER_TRANSIENT_WEIGHTED;
    request.model_bass_character_confidence = 0.9f;
    DspAutonomousIntelligenceDecision model_decision{};
    if (dsp_autonomous_intelligence_decide(scan, &request, &model_decision) != DSP_OK ||
        !model_decision.valid || !model_decision.bass_valid ||
        model_decision.track_generation != 55)
        return fail(13);
    DspAutonomousIntelligenceDecision low_confidence_model{};
    request.model_assessment_generation = 54;
    if (dsp_autonomous_intelligence_decide(scan, &request, &low_confidence_model) != DSP_ERR_INVALID_ARG)
        return fail(18);
    request.model_assessment_generation = 55;
    request.model_bass_character_confidence = 0.59f;
    if (dsp_autonomous_intelligence_decide(scan, &request, &low_confidence_model) != DSP_OK ||
        !low_confidence_model.valid)
        return fail(14);
    request.model_bass_character_accepted = 0;
    request.model_bass_character_confidence = 0.9f;
    DspAutonomousIntelligenceDecision abstained_model{};
    if (dsp_autonomous_intelligence_decide(scan, &request, &abstained_model) != DSP_OK ||
        !abstained_model.valid)
        return fail(15);
    request.model_bass_character_valid = 0;
    request.model_bass_character_accepted = 1;
    if (dsp_autonomous_intelligence_decide(scan, &request, &model_decision) != DSP_ERR_INVALID_ARG)
        return fail(16);
    request.model_bass_character_accepted = 0;
    request.model_bass_character = 99;
    request.model_bass_character_valid = 1;
    if (dsp_autonomous_intelligence_decide(scan, &request, &model_decision) != DSP_ERR_INVALID_ARG)
        return fail(17);
    request.model_bass_character_valid = 0;
    request.model_bass_character = 0;

    // The decision can be applied without altering the manual EQ bank.
    DspConfig config{};
    config.sample_rate = 48000.f;
    config.channels = 2;
    config.max_block = 512;
    config.enable_eq = 1;
    DspEngine* engine = dsp_create(&config);
    if (!engine) {
        dsp_track_scan_destroy(scan);
        return fail(9);
    }
    DspEqBand manual{};
    manual.freq_hz = 1000.f;
    manual.gain_db = 2.f;
    manual.q = 1.f;
    manual.type = 0;
    if (dsp_eq_set_bands(engine, &manual, 1) != DSP_OK ||
        dsp_apply_autonomous_intelligence_decision(engine, &decision) != DSP_OK ||
        dsp_eq_band_count(engine) != 1)
        return fail(10);

    if (dsp_apply_autonomous_intelligence_decision_for_generation(
            engine, &model_decision, 54) != DSP_ERR_INVALID_ARG ||
        dsp_apply_autonomous_intelligence_decision_for_generation(
            engine, &model_decision, 55) != DSP_OK)
        return fail(19);

    // Track replacement clears every autonomous subsystem while preserving
    // the user's manual EQ bank and other user-owned processing controls.
    if (dsp_reset_autonomous_intelligence_controls(nullptr) != DSP_ERR_INVALID_ARG ||
        dsp_reset_autonomous_intelligence_controls(engine) != DSP_OK ||
        dsp_eq_band_count(engine) != 1 ||
        dsp_adaptive_eq_is_enabled(engine) != 0 ||
        dsp_auto_bass_is_enabled(engine) != 0 ||
        dsp_auto_vb_is_enabled(engine) != 0 ||
        dsp_auto_preamp_is_enabled(engine) != 0 ||
        dsp_auto_gain_is_enabled(engine) != 0 ||
        std::fabs(dsp_auto_bass_get_target_db(engine)) > 1.0e-6f ||
        std::fabs(dsp_auto_vb_get_target(engine)) > 1.0e-6f ||
        std::fabs(dsp_auto_preamp_get_target_db(engine)) > 1.0e-6f ||
        std::fabs(dsp_auto_gain_get_max_boost_db(engine)) > 1.0e-6f)
        return fail(12);

    // A stale route must fail closed and cannot be applied.
    request.route_identity = 322;
    DspAutonomousIntelligenceDecision stale{};
    if (dsp_autonomous_intelligence_decide(scan, &request, &stale) != DSP_OK ||
        stale.valid || (stale.status & (1u << 1)) == 0 ||
        dsp_apply_autonomous_intelligence_decision(engine, &stale) != DSP_ERR_INVALID_ARG)
        return fail(11);

    dsp_destroy(engine);
    dsp_track_scan_destroy(scan);
    return 0;
}
