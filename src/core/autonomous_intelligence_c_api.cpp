#include "dsp_engine.h"
#include "core/autonomous_intelligence_coordinator.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <array>

namespace {
bool valid_bool(int value) noexcept { return value == 0 || value == 1; }

dsp::TrackScanSnapshot make_snapshot(const DspTrackScanSnapshot& input) noexcept {
    dsp::TrackScanSnapshot out{};
    out.state = static_cast<dsp::TrackScanState>(input.state);
    out.expected_duration_seconds = input.expected_duration_seconds;
    out.processed_duration_seconds = input.processed_duration_seconds;
    out.progress = input.progress;
    out.report_ready = input.report_ready != 0;
    const auto& a = input.analysis;
    auto& b = out.analysis;
    b.duration_seconds = a.duration_seconds;
    b.active_seconds = a.active_seconds;
    b.silence_seconds = a.silence_seconds;
    b.integrated_rms_db = a.integrated_rms_db;
    b.bass_rms_db = a.bass_rms_db;
    b.bass_prominence_db = a.bass_prominence_db;
    for (std::size_t i = 0; i < 8; ++i) {
        b.band_rms_db[i] = a.band_rms_db[i];
        b.band_prominence_db[i] = a.band_prominence_db[i];
    }
    b.spectral_confidence = a.spectral_confidence;
    b.sample_peak_db = a.sample_peak_db;
    b.sample_peak_safety_ceiling_db = a.sample_peak_safety_ceiling_db;
    b.required_sample_peak_reduction_db = a.required_sample_peak_reduction_db;
    b.true_peak_db = a.true_peak_db;
    b.true_peak_safety_ceiling_db = a.true_peak_safety_ceiling_db;
    b.required_true_peak_reduction_db = a.required_true_peak_reduction_db;
    b.true_peak_confidence = a.true_peak_confidence;
    b.required_output_reduction_db = a.required_output_reduction_db;
    b.mean_crest_db = a.mean_crest_db;
    b.max_crest_db = a.max_crest_db;
    b.crest_p90_db = a.crest_p90_db;
    b.high_crest_seconds_ratio = a.high_crest_seconds_ratio;
    b.loudness_p10_db = a.loudness_p10_db;
    b.loudness_p50_db = a.loudness_p50_db;
    b.loudness_p95_db = a.loudness_p95_db;
    b.loudness_range_db = a.loudness_range_db;
    b.rising_seconds = a.rising_seconds;
    b.falling_seconds = a.falling_seconds;
    b.transition_seconds = a.transition_seconds;

    const auto& src = input.intelligence;
    auto& dst = out.intelligence;
    dst.sufficient_data = src.sufficient_data != 0;
    dst.finding_count = std::min<std::size_t>(src.finding_count, 6);
    dst.recommendation_count = std::min<std::size_t>(src.recommendation_count, 6);
    for (std::size_t i = 0; i < dst.finding_count; ++i) {
        dst.findings[i].trait = static_cast<dsp::TrackTrait>(src.findings[i].trait);
        dst.findings[i].confidence = src.findings[i].confidence;
        dst.findings[i].primary_evidence = src.findings[i].primary_evidence;
        dst.findings[i].secondary_evidence = src.findings[i].secondary_evidence;
    }
    for (std::size_t i = 0; i < dst.recommendation_count; ++i) {
        dst.recommendations[i].recommendation =
            static_cast<dsp::TrackRecommendation>(src.recommendations[i].recommendation);
        dst.recommendations[i].confidence = src.recommendations[i].confidence;
        dst.recommendations[i].supporting_trait =
            static_cast<dsp::TrackTrait>(src.recommendations[i].supporting_trait);
    }
    return out;
}

void copy_plan(const dsp::AdaptiveEqPlan& input, DspAdaptiveEqPlan& out) noexcept {
    out = DspAdaptiveEqPlan{};
    out.band_count = static_cast<uint32_t>(input.band_count);
    out.confidence = input.confidence;
    out.positive_gain_sum_db = input.positive_gain_sum_db;
    out.available_boost_budget_db = input.available_boost_budget_db;
    out.status = input.status;
    out.valid = input.valid ? 1 : 0;
    for (std::size_t i = 0; i < input.band_count && i < DSP_EQ_MAX_BANDS; ++i) {
        out.center_hz[i] = input.center_hz[i];
        out.gain_db[i] = input.gain_db[i];
    }
}
} // namespace

extern "C" DspError dsp_autonomous_intelligence_decide(
    const DspTrackScanSession* session,
    const DspAutonomousIntelligenceRequest* request,
    DspAutonomousIntelligenceDecision* out) {
    if (!session || !request || !out ||
        request->device.kind > DSP_OUTPUT_DEVICE_CUSTOM ||
        request->eq_mode > DSP_ADAPTIVE_EQ_CUSTOM ||
        !valid_bool(request->adaptive_eq_enabled) ||
        !valid_bool(request->virtual_bass_enabled) ||
        !valid_bool(request->enable_auto_bass) ||
        !valid_bool(request->enable_auto_preamp) ||
        !valid_bool(request->enable_auto_gain) ||
        !valid_bool(request->calibration.valid) ||
        !valid_bool(request->model_bass_character_valid) ||
        !valid_bool(request->model_bass_character_accepted) ||
        (request->model_bass_character_valid &&
         (request->model_bass_character > DSP_BASS_CHARACTER_BROAD_OR_BALANCED ||
          !std::isfinite(request->model_bass_character_confidence) ||
          request->model_bass_character_confidence < 0.f ||
          request->model_bass_character_confidence > 1.f ||
          (request->model_bass_character_accepted &&
           (request->track_generation == 0 ||
            request->model_assessment_generation != request->track_generation)))) ||
        (!request->model_bass_character_valid && request->model_bass_character_accepted))
        return DSP_ERR_INVALID_ARG;

    DspTrackScanSnapshot native_snapshot{};
    const DspError snapshot_result = dsp_track_scan_get_snapshot(session, &native_snapshot);
    if (snapshot_result != DSP_OK) return snapshot_result;

    dsp::AutonomousIntelligenceRequest input{};
    input.scan = make_snapshot(native_snapshot);
    input.route_identity = request->route_identity;
    input.device.kind = static_cast<dsp::OutputDeviceKind>(request->device.kind);
    input.device.classification_confidence = request->device.classification_confidence;
    input.device.max_bass_enhancement_db = request->device.max_bass_enhancement_db;
    input.device.max_total_adaptive_boost_db = request->device.max_total_adaptive_boost_db;
    input.device.bass_protection_start_hz = request->device.bass_protection_start_hz;
    input.device.route_identity = request->device.route_identity;
    if (request->calibration.valid) {
        input.device.acoustically_calibrated = true;
        input.device.calibration_confidence = request->calibration.confidence;
        input.device.calibration_route_identity = request->calibration.route_identity;
        for (std::size_t i = 0; i < 8; ++i)
            input.device.acoustic_correction_db[i] = request->calibration.correction_db[i];
    }
    input.listener_preferences.bass_db = request->listener_preferences.bass_db;
    input.listener_preferences.mids_db = request->listener_preferences.mids_db;
    input.listener_preferences.treble_db = request->listener_preferences.treble_db;
    input.listener_preferences.loudness_db = request->listener_preferences.loudness_db;
    input.listener_preferences.confidence = request->listener_preferences.confidence;
    input.listener_preferences.observations = request->listener_preferences.observations;
    input.eq_mode = static_cast<dsp::AdaptiveEqMode>(request->eq_mode);
    for (std::size_t i = 0; i < 3; ++i)
        input.custom_eq_priority[i] = request->custom_priority[i];
    for (std::size_t i = 0; i < 4; ++i) {
        input.headroom.requested_db[i] = request->requested_headroom_db[i];
        input.headroom.weight[i] = request->headroom_weight[i];
    }
    input.headroom.available_headroom_db = request->available_headroom_db;
    input.headroom.required_peak_reduction_db = request->required_peak_reduction_db;
    input.headroom.safety_margin_db = request->safety_margin_db;
    input.adaptive_eq_enabled = request->adaptive_eq_enabled != 0;
    input.virtual_bass_enabled = request->virtual_bass_enabled != 0;
    input.virtual_bass_requested_amount = request->virtual_bass_requested_amount;
    input.output_low_frequency_capability = request->output_low_frequency_capability;
    input.model_bass_character_accepted = request->model_bass_character_valid != 0 &&
        request->model_bass_character_accepted != 0;
    input.model_bass_character = static_cast<dsp::BassCharacter>(request->model_bass_character);
    input.model_bass_character_confidence = request->model_bass_character_confidence;
    input.track_generation = request->track_generation;
    input.model_assessment_generation = request->model_assessment_generation;

    const dsp::AutonomousIntelligenceDecision decision =
        dsp::AutonomousIntelligenceCoordinator::decide(input);
    DspAutonomousIntelligenceDecision result{};
    result.valid = decision.valid ? 1 : 0;
    result.status = decision.status;
    result.route_identity = decision.route_identity;
    result.track_generation = request->track_generation;
    copy_plan(decision.adaptive_eq, result.adaptive_eq);
    result.bass_valid = decision.bass.valid ? 1 : 0;
    result.bass_target_boost_db = decision.bass.target_boost_db;
    result.bass_confidence = decision.bass.confidence;
    result.bass_reasons = decision.bass.reasons;
    result.bass_strategy = static_cast<uint32_t>(decision.bass.strategy);
    for (std::size_t i = 0; i < 4; ++i)
        result.granted_headroom_db[i] = decision.headroom.shared.granted_db[i];
    result.total_available_headroom_db = decision.headroom.shared.total_available_db;
    result.reserved_peak_reduction_db = decision.headroom.shared.reserved_peak_reduction_db;
    result.reserved_safety_margin_db = decision.headroom.shared.reserved_safety_margin_db;
    result.remaining_headroom_db = decision.headroom.shared.remaining_db;
    result.virtual_bass_enabled = decision.virtual_bass.enabled ? 1 : 0;
    result.virtual_bass_amount = decision.virtual_bass.amount;
    result.virtual_bass_confidence = decision.virtual_bass.confidence;
    result.virtual_bass_reason = static_cast<uint32_t>(decision.virtual_bass.reason);
    result.virtual_bass_reserved_headroom_db = decision.virtual_bass_reserved_headroom_db;
    result.enable_auto_bass = request->enable_auto_bass;
    result.enable_auto_preamp = request->enable_auto_preamp;
    result.enable_auto_gain = request->enable_auto_gain;
    result.adaptive_eq_enabled = request->adaptive_eq_enabled;
    *out = result;
    return DSP_OK;
}

extern "C" DspError dsp_apply_autonomous_intelligence_decision(
    DspEngine* engine, const DspAutonomousIntelligenceDecision* decision) {
    if (!engine || !decision || !decision->valid ||
        !valid_bool(decision->adaptive_eq_enabled) ||
        !valid_bool(decision->enable_auto_bass) ||
        !valid_bool(decision->enable_auto_preamp) ||
        !valid_bool(decision->enable_auto_gain) ||
        !valid_bool(decision->virtual_bass_enabled) ||
        !decision->adaptive_eq.valid ||
        decision->adaptive_eq.band_count != DSP_EQ_MAX_BANDS ||
        !std::isfinite(decision->bass_target_boost_db) ||
        decision->bass_target_boost_db < 0.f ||
        decision->bass_target_boost_db > 12.f ||
        !std::isfinite(decision->virtual_bass_amount) ||
        decision->virtual_bass_amount < 0.f ||
        decision->virtual_bass_amount > 1.f)
        return DSP_ERR_INVALID_ARG;
    for (std::size_t i = 0; i < DSP_EQ_MAX_BANDS; ++i) {
        if (!std::isfinite(decision->adaptive_eq.gain_db[i]) ||
            decision->adaptive_eq.gain_db[i] < -12.f ||
            decision->adaptive_eq.gain_db[i] > 12.f)
            return DSP_ERR_INVALID_ARG;
    }
    for (std::size_t i = 0; i < 4; ++i) {
        if (!std::isfinite(decision->granted_headroom_db[i]) ||
            decision->granted_headroom_db[i] < 0.f ||
            decision->granted_headroom_db[i] > 24.f)
            return DSP_ERR_INVALID_ARG;
    }

    DspError err = DSP_OK;
    if (decision->adaptive_eq_enabled) {
        err = dsp_adaptive_eq_apply_plan(engine, &decision->adaptive_eq);
    } else {
        err = dsp_adaptive_eq_set_gains(engine, decision->adaptive_eq.gain_db,
                                        static_cast<int>(DSP_EQ_MAX_BANDS));
        if (err == DSP_OK) err = dsp_adaptive_eq_enable(engine, 0);
    }
    if (err != DSP_OK) return err;

    const float bass_grant = decision->granted_headroom_db[1];
    err = dsp_auto_bass_set_target_db(engine,
        decision->enable_auto_bass ? bass_grant : 0.f);
    if (err == DSP_OK)
        err = dsp_auto_bass_enable(engine, decision->enable_auto_bass);
    if (err != DSP_OK) return err;

    err = dsp_auto_vb_set_target(engine,
        decision->virtual_bass_enabled ? decision->virtual_bass_amount : 0.f);
    if (err == DSP_OK)
        err = dsp_auto_vb_enable(engine, decision->virtual_bass_enabled);
    if (err != DSP_OK) return err;

    const float preamp_grant = decision->granted_headroom_db[2];
    err = dsp_auto_preamp_set_target_db(engine,
        decision->enable_auto_preamp ? preamp_grant : 0.f);
    if (err == DSP_OK)
        err = dsp_auto_preamp_enable(engine, decision->enable_auto_preamp);
    if (err != DSP_OK) return err;

    const float gain_grant = decision->granted_headroom_db[3];
    err = dsp_auto_gain_set_max_boost_db(engine,
        decision->enable_auto_gain ? gain_grant : 0.f);
    if (err == DSP_OK)
        err = dsp_auto_gain_enable(engine, decision->enable_auto_gain);
    return err;
}


extern "C" DspError dsp_reset_autonomous_intelligence_controls(DspEngine* engine) {
    if (!engine) return DSP_ERR_INVALID_ARG;
    const std::array<float, DSP_EQ_MAX_BANDS> zero_gains{};
    DspError err = dsp_adaptive_eq_set_gains(engine, zero_gains.data(),
        static_cast<int>(DSP_EQ_MAX_BANDS));
    if (err == DSP_OK) err = dsp_adaptive_eq_enable(engine, 0);
    if (err == DSP_OK) err = dsp_auto_bass_set_target_db(engine, 0.f);
    if (err == DSP_OK) err = dsp_auto_bass_enable(engine, 0);
    if (err == DSP_OK) err = dsp_auto_vb_set_target(engine, 0.f);
    if (err == DSP_OK) err = dsp_auto_vb_enable(engine, 0);
    if (err == DSP_OK) err = dsp_auto_preamp_set_target_db(engine, 0.f);
    if (err == DSP_OK) err = dsp_auto_preamp_enable(engine, 0);
    if (err == DSP_OK) err = dsp_auto_gain_set_max_boost_db(engine, 0.f);
    if (err == DSP_OK) err = dsp_auto_gain_enable(engine, 0);
    if (err == DSP_OK) err = dsp_apply_track_headroom_hint(engine, 0.f, 0.f);
    return err;
}


extern "C" DspError dsp_apply_autonomous_intelligence_decision_for_generation(
    DspEngine* engine, const DspAutonomousIntelligenceDecision* decision,
    uint64_t current_track_generation) {
    if (!decision || current_track_generation == 0 ||
        decision->track_generation == 0 ||
        decision->track_generation != current_track_generation)
        return DSP_ERR_INVALID_ARG;
    return dsp_apply_autonomous_intelligence_decision(engine, decision);
}

