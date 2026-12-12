#include "core/autonomous_intelligence_coordinator.h"
#include <cassert>
#include <limits>
using namespace dsp;
static AutonomousIntelligenceRequest valid_request() {
    AutonomousIntelligenceRequest r{};
    r.scan.state = TrackScanState::Completed;
    r.scan.report_ready = true;
    r.scan.intelligence.sufficient_data = true;
    r.scan.analysis.duration_seconds = 30.0;
    r.scan.analysis.active_seconds = 30.0;
    r.scan.analysis.integrated_rms_db = -18.f;
    r.scan.analysis.bass_rms_db = -20.f;
    r.scan.analysis.bass_prominence_db = -2.f;
    r.scan.analysis.spectral_confidence = 0.95f;
    r.scan.analysis.sample_peak_db = -3.f;
    r.scan.analysis.true_peak_db = -2.f;
    r.scan.analysis.required_sample_peak_reduction_db = 0.f;
    r.scan.analysis.required_true_peak_reduction_db = 0.f;
    r.scan.analysis.required_output_reduction_db = 0.f;
    r.scan.analysis.crest_p90_db = 8.f;
    r.scan.analysis.high_crest_seconds_ratio = 0.02f;
    r.scan.analysis.band_prominence_db = {{-2.f,-3.f,-10.f,-12.f,-8.f,-7.f,-6.f,-5.f}};
    r.route_identity = 77;
    r.device.kind = OutputDeviceKind::PhoneSpeaker;
    r.device.classification_confidence = 1.f;
    r.device.max_bass_enhancement_db = 3.f;
    r.device.max_total_adaptive_boost_db = 4.f;
    r.device.bass_protection_start_hz = 120.f;
    r.device.route_identity = 77;
    r.headroom.available_headroom_db = 9.f;
    r.headroom.safety_margin_db = 1.f;
    r.headroom.requested_db[static_cast<std::size_t>(HeadroomConsumer::AdaptiveEq)] = 2.f;
    r.headroom.requested_db[static_cast<std::size_t>(HeadroomConsumer::BassEnhancement)] = 2.f;
    r.headroom.requested_db[static_cast<std::size_t>(HeadroomConsumer::AutoPreamp)] = 1.f;
    r.headroom.requested_db[static_cast<std::size_t>(HeadroomConsumer::AutoGain)] = 1.f;
    r.listener_preferences.confidence = 0.8f;
    r.listener_preferences.bass_db = 1.5f;
    r.listener_preferences.mids_db = 0.5f;
    r.listener_preferences.treble_db = 0.25f;
    r.output_low_frequency_capability = 0.35f;
    r.virtual_bass_enabled = true;
    r.virtual_bass_requested_amount = 0.5f;
    return r;
}
int main() {
    auto r = valid_request();
    auto d = AutonomousIntelligenceCoordinator::decide(r);
    assert(d.valid && d.route_identity == 77);
    assert(d.adaptive_eq.valid && d.headroom.valid);
    assert(d.virtual_bass.enabled);
    assert(d.virtual_bass_reserved_headroom_db ==
           AutonomousIntelligenceCoordinator::kVirtualBassHeadroomReservationDb);
    assert(d.headroom.shared.total_granted_db <=
        d.headroom.shared.total_available_db -
        d.headroom.shared.reserved_peak_reduction_db -
        d.headroom.shared.reserved_safety_margin_db + 1.0e-4f);
    assert(d.headroom.granted_bass_boost_db <= d.bass.target_boost_db + 1.0e-4f);

    r.route_identity = 78;
    auto mismatch = AutonomousIntelligenceCoordinator::decide(r);
    assert(!mismatch.valid && (mismatch.status & kAutonomousIntelligenceRouteMismatch));

    r = valid_request(); r.adaptive_eq_enabled = false;
    auto eq_disabled = AutonomousIntelligenceCoordinator::decide(r);
    assert(eq_disabled.valid);
    assert(eq_disabled.headroom.shared.granted_db[
        static_cast<std::size_t>(HeadroomConsumer::AdaptiveEq)] == 0.f);

    r = valid_request(); r.scan.report_ready = false;
    auto incomplete = AutonomousIntelligenceCoordinator::decide(r);
    assert(!incomplete.valid && (incomplete.status & kAutonomousIntelligenceInvalidScan));

    r = valid_request(); r.headroom.available_headroom_db = 0.f;
    r.headroom.safety_margin_db = 0.f;
    auto no_headroom = AutonomousIntelligenceCoordinator::decide(r);
    assert(no_headroom.valid && no_headroom.headroom.granted_bass_boost_db == 0.f);
    assert(no_headroom.adaptive_eq.positive_gain_sum_db <= 1.0e-5f);

    // Measured peak reduction is reserved once for both the shared
    // allocator and the EQ planner, even when the host demand omitted it.
    r = valid_request();
    r.scan.analysis.required_true_peak_reduction_db = 2.f;
    auto peak_reserved = AutonomousIntelligenceCoordinator::decide(r);
    assert(peak_reserved.valid);
    assert(peak_reserved.headroom.shared.reserved_peak_reduction_db == 2.f);

    // A stricter host reserve than the scan's own peak estimate must not
    // be reintroduced into the adaptive EQ planner's boost allowance.
    r = valid_request();
    r.scan.analysis.required_true_peak_reduction_db = 1.f;
    r.headroom.required_peak_reduction_db = 3.f;
    auto stricter_host_reserve = AutonomousIntelligenceCoordinator::decide(r);
    assert(stricter_host_reserve.valid);
    assert(stricter_host_reserve.headroom.shared.reserved_peak_reduction_db == 3.f);
    assert(stricter_host_reserve.adaptive_eq.positive_gain_sum_db <=
        stricter_host_reserve.headroom.shared.granted_db[
            static_cast<std::size_t>(HeadroomConsumer::AdaptiveEq)] + 1.0e-4f);

    // A low-confidence category cannot authorize positive device-specific
    // enhancement even when its category label is known.
    r = valid_request();
    r.device.classification_confidence = 0.3f;
    auto low_confidence = AutonomousIntelligenceCoordinator::decide(r);
    assert(low_confidence.valid);
    assert(low_confidence.headroom.granted_bass_boost_db == 0.f);
    assert(low_confidence.adaptive_eq.positive_gain_sum_db <= 1.0e-5f);

    r = valid_request(); r.device.kind = OutputDeviceKind::Unknown;
    r.device.classification_confidence = 0.f; r.device.max_bass_enhancement_db = 0.f;
    auto unknown = AutonomousIntelligenceCoordinator::decide(r);
    assert(unknown.valid && !unknown.virtual_bass.enabled);
    assert(unknown.headroom.granted_bass_boost_db == 0.f);


    // Model character evidence is opt-in and can affect only the bounded bass
    // policy. The shared allocator remains the final authority.
    r = valid_request();
    r.model_bass_character_accepted = true;
    r.track_generation = 101;
    r.model_assessment_generation = 101;
    r.model_bass_character = BassCharacter::TransientWeighted;
    r.model_bass_character_confidence = 0.95f;
    auto model_selected = AutonomousIntelligenceCoordinator::decide(r);
    assert(model_selected.valid);
    assert(model_selected.bass.bass_character == BassCharacter::TransientWeighted);
    assert(model_selected.headroom.granted_bass_boost_db <=
           model_selected.bass.target_boost_db + 1.0e-4f);
    r.model_bass_character_confidence = 0.59f;
    auto model_below_floor = AutonomousIntelligenceCoordinator::decide(r);
    assert(model_below_floor.valid);
    assert(model_below_floor.bass.bass_character != BassCharacter::TransientWeighted ||
           model_below_floor.bass.bass_character_confidence < 0.60f);
    r.model_assessment_generation = 100;
    auto stale_model_evidence = AutonomousIntelligenceCoordinator::decide(r);
    assert(!stale_model_evidence.valid &&
           (stale_model_evidence.status & kAutonomousIntelligenceInvalidInput));
    r.model_assessment_generation = 101;
    r.model_bass_character_confidence = std::numeric_limits<float>::quiet_NaN();
    auto invalid_model_evidence = AutonomousIntelligenceCoordinator::decide(r);
    assert(!invalid_model_evidence.valid &&
           (invalid_model_evidence.status & kAutonomousIntelligenceInvalidInput));
\n    r = valid_request(); r.listener_preferences.bass_db =
        std::numeric_limits<float>::quiet_NaN();
    auto invalid = AutonomousIntelligenceCoordinator::decide(r);
    assert(!invalid.valid && (invalid.status & kAutonomousIntelligenceInvalidInput));

    r = valid_request(); r.device.acoustically_calibrated = true;
    r.device.calibration_confidence = 0.8f;
    r.device.calibration_route_identity = 77;
    r.device.acoustic_correction_db.fill(1.f);
    auto calibrated = AutonomousIntelligenceCoordinator::decide(r);
    assert(calibrated.valid);
    assert((calibrated.status & kAutonomousIntelligenceCalibrationIgnored) == 0);
    return 0;
}
