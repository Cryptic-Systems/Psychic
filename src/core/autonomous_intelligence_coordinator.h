#pragma once
/*
 * Stage 9: deterministic host-side autonomous decision aggregation.
 * Control-thread only: no I/O, allocation, locking, inference, or DSP apply.
 */
#include "autonomous_bass_policy.h"
#include "adaptive_eq_planner.h"
#include "harmonic_virtual_bass_policy.h"
#include "adaptive_headroom_budget.h"
#include "track_scan_session.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace dsp {
enum AutonomousIntelligenceStatus : uint32_t {
    kAutonomousIntelligenceReady = 0,
    kAutonomousIntelligenceInvalidScan = 1u << 0,
    kAutonomousIntelligenceRouteMismatch = 1u << 1,
    kAutonomousIntelligenceInvalidInput = 1u << 2,
    kAutonomousIntelligenceEqUnavailable = 1u << 3,
    kAutonomousIntelligenceBassUnavailable = 1u << 4,
    kAutonomousIntelligenceVirtualBassNotGranted = 1u << 5,
    kAutonomousIntelligenceCalibrationIgnored = 1u << 6
};
struct AutonomousIntelligenceRequest {
    TrackScanSnapshot scan{};
    OutputDeviceProfile device{};
    uint64_t route_identity = 0;
    ListenerPreferenceProfile listener_preferences{};
    AdaptiveEqMode eq_mode = AdaptiveEqMode::Balanced;
    std::array<float, 3> custom_eq_priority{{0.5f, 0.5f, 0.5f}};
    HeadroomDemand headroom{};
    bool adaptive_eq_enabled = true;
    bool virtual_bass_enabled = false;
    float virtual_bass_requested_amount = 0.f;
    float output_low_frequency_capability = 0.5f;
    uint64_t track_generation = 0;
    uint64_t model_assessment_generation = 0;
    bool model_bass_character_accepted = false;
    BassCharacter model_bass_character = BassCharacter::Indeterminate;
    float model_bass_character_confidence = 0.f;
};
struct AutonomousIntelligenceDecision {
    bool valid = false;
    uint32_t status = kAutonomousIntelligenceInvalidInput;
    uint64_t route_identity = 0;
    AdaptiveEqPlan adaptive_eq{};
    AutonomousBassDecision bass{};
    AutonomousBassAllocation headroom{};
    HarmonicVirtualBassDecision virtual_bass{};
    float virtual_bass_reserved_headroom_db = 0.f;
    float unallocated_headroom_db = 0.f;
};
class AutonomousIntelligenceCoordinator {
public:
    static constexpr float kVirtualBassHeadroomReservationDb = 1.f;
    static AutonomousIntelligenceDecision decide(
        const AutonomousIntelligenceRequest& request) noexcept {
        AutonomousIntelligenceDecision out{};
        out.route_identity = request.route_identity;
        if (request.scan.state != TrackScanState::Completed ||
            !request.scan.report_ready ||
            !request.scan.intelligence.sufficient_data) {
            out.status = kAutonomousIntelligenceInvalidScan;
            return out;
        }
        if (request.route_identity == 0 ||
            request.device.route_identity != request.route_identity) {
            out.status = kAutonomousIntelligenceRouteMismatch;
            return out;
        }
        if (!valid_inputs(request)) {
            out.status = kAutonomousIntelligenceInvalidInput;
            return out;
        }
        HeadroomDemand demand = request.headroom;
        const float measured_peak_reserve = std::max(
            request.scan.analysis.required_sample_peak_reduction_db,
            request.scan.analysis.required_true_peak_reduction_db);
        demand.required_peak_reduction_db = std::max(
            demand.required_peak_reduction_db, measured_peak_reserve);
        const float peak_reserve = demand.required_peak_reduction_db;
        const float safety_reserve = demand.safety_margin_db;
        const float gross_pool = std::max(0.f,
            demand.available_headroom_db - peak_reserve - safety_reserve);

        // A weak or unknown route classification cannot authorize
        // device-specific positive bass/EQ enhancement.
        OutputDeviceProfile policy_device = request.device;
        if (policy_device.kind == OutputDeviceKind::Unknown ||
            policy_device.classification_confidence < 0.5f) {
            policy_device.kind = OutputDeviceKind::Unknown;
            policy_device.max_bass_enhancement_db = 0.f;
            policy_device.max_total_adaptive_boost_db = 0.f;
        }

        AutonomousBassContext bass_context{};
        bass_context.output_low_frequency_capability =
            request.output_low_frequency_capability;
        bass_context.output_profile_confidence = policy_device.classification_confidence;
        bass_context.listener_bass_preference_db = request.listener_preferences.bass_db;
        bass_context.listener_preference_confidence = request.listener_preferences.confidence;
        bass_context.available_headroom_db = gross_pool;
        bass_context.maximum_bass_boost_db = policy_device.max_bass_enhancement_db;
        bass_context.model_character_accepted = request.model_bass_character_accepted;
        bass_context.model_character = request.model_bass_character;
        bass_context.model_character_confidence = request.model_bass_character_confidence;
        out.bass = AutonomousBassPolicy::decide(request.scan, bass_context);

        const auto eq_index = static_cast<std::size_t>(HeadroomConsumer::AdaptiveEq);
        const auto bass_index = static_cast<std::size_t>(HeadroomConsumer::BassEnhancement);
        if (!request.adaptive_eq_enabled) demand.requested_db[eq_index] = 0.f;
        if (!out.bass.valid) {
            demand.requested_db[bass_index] = 0.f;
            out.status |= kAutonomousIntelligenceBassUnavailable;
        } else {
            demand.requested_db[bass_index] = std::min(
                demand.requested_db[bass_index] > 0.f
                    ? demand.requested_db[bass_index] : out.bass.target_boost_db,
                out.bass.target_boost_db);
        }

        const BassCharacterReport character =
            BassCharacterIntelligence::classify(request.scan.analysis);
        const auto virtual_bass = HarmonicVirtualBassPolicy::plan(
            character, policy_device, request.virtual_bass_enabled,
            request.virtual_bass_requested_amount, gross_pool);
        if (virtual_bass.enabled) {
            out.virtual_bass_reserved_headroom_db =
                kVirtualBassHeadroomReservationDb;
            demand.available_headroom_db = std::max(0.f,
                demand.available_headroom_db - out.virtual_bass_reserved_headroom_db);
        }
        out.headroom.shared = UnifiedHeadroomAllocator::allocate(demand);
        out.headroom.valid = true;
        out.headroom.granted_bass_boost_db =
            out.headroom.shared.granted_db[bass_index];
        out.headroom.remaining_headroom_db = out.headroom.shared.remaining_db;
        out.unallocated_headroom_db = out.headroom.shared.remaining_db;

        AdaptiveEqRequest eq_request{};
        eq_request.analysis = request.scan.analysis;
        eq_request.device = policy_device;
        eq_request.mode = request.eq_mode;
        eq_request.custom_priority = request.custom_eq_priority;
        eq_request.listener_preferences = request.listener_preferences;
        eq_request.enabled = request.adaptive_eq_enabled;
        // Reconstruct only the peak requirement the EQ planner itself deducts.
        // The allocator may reserve a stricter host-supplied peak allowance;
        // that extra reserve must not be reintroduced as positive EQ budget.
        eq_request.available_headroom_db =
            out.headroom.shared.granted_db[eq_index] +
            measured_peak_reserve +
            out.headroom.shared.reserved_safety_margin_db;
        eq_request.safety_margin_db =
            out.headroom.shared.reserved_safety_margin_db;
        out.adaptive_eq = AdaptiveEqPlanner::plan(eq_request);
        if (!out.adaptive_eq.valid)
            out.status |= kAutonomousIntelligenceEqUnavailable;
        out.virtual_bass = virtual_bass;
        if (!out.virtual_bass.enabled && request.virtual_bass_enabled)
            out.status |= kAutonomousIntelligenceVirtualBassNotGranted;
        if ((out.adaptive_eq.status & kAdaptiveEqCalibrationRejected) != 0 ||
            request.device.calibration_rejected ||
            (request.device.acoustically_calibrated &&
             request.device.calibration_route_identity != request.route_identity))
            out.status |= kAutonomousIntelligenceCalibrationIgnored;
        out.valid = out.adaptive_eq.valid && out.headroom.valid;
        if (!out.valid && out.status == kAutonomousIntelligenceReady)
            out.status |= kAutonomousIntelligenceEqUnavailable;
        return out;
    }
private:
    static bool valid_inputs(const AutonomousIntelligenceRequest& r) noexcept {
        if (!ListenerPreferenceLearner::valid(r.listener_preferences) ||
            (!r.model_bass_character_accepted && !std::isfinite(r.model_bass_character_confidence)) ||
            (r.model_bass_character_accepted &&
             (r.track_generation == 0 || r.model_assessment_generation != r.track_generation ||
              static_cast<uint32_t>(r.model_bass_character) >
                  static_cast<uint32_t>(BassCharacter::BroadOrBalanced) ||
              !std::isfinite(r.model_bass_character_confidence) ||
              r.model_bass_character_confidence < 0.f ||
              r.model_bass_character_confidence > 1.f)) ||
            !std::isfinite(r.output_low_frequency_capability) ||
            r.output_low_frequency_capability < 0.f ||
            r.output_low_frequency_capability > 1.f ||
            !std::isfinite(r.virtual_bass_requested_amount) ||
            r.virtual_bass_requested_amount < 0.f ||
            r.virtual_bass_requested_amount > 1.f ||
            !std::isfinite(r.headroom.available_headroom_db) ||
            r.headroom.available_headroom_db < 0.f ||
            r.headroom.available_headroom_db > 48.f ||
            !std::isfinite(r.headroom.required_peak_reduction_db) ||
            r.headroom.required_peak_reduction_db < 0.f ||
            r.headroom.required_peak_reduction_db > 48.f ||
            !std::isfinite(r.scan.analysis.required_sample_peak_reduction_db) ||
            r.scan.analysis.required_sample_peak_reduction_db < 0.f ||
            r.scan.analysis.required_sample_peak_reduction_db > 48.f ||
            !std::isfinite(r.scan.analysis.required_true_peak_reduction_db) ||
            r.scan.analysis.required_true_peak_reduction_db < 0.f ||
            r.scan.analysis.required_true_peak_reduction_db > 48.f ||
            !std::isfinite(r.headroom.safety_margin_db) ||
            r.headroom.safety_margin_db < 0.f ||
            r.headroom.safety_margin_db > 12.f)
            return false;
        for (float v : r.headroom.requested_db)
            if (!std::isfinite(v) || v < 0.f || v > 24.f) return false;
        for (float v : r.headroom.weight)
            if (!std::isfinite(v) || v < 0.f || v > 100.f) return false;
        for (float v : r.custom_eq_priority)
            if (!std::isfinite(v) || v < 0.f || v > 1.f) return false;
        if (!std::isfinite(r.device.classification_confidence) ||
            r.device.classification_confidence < 0.f ||
            r.device.classification_confidence > 1.f ||
            !std::isfinite(r.device.max_bass_enhancement_db) ||
            r.device.max_bass_enhancement_db < 0.f ||
            r.device.max_bass_enhancement_db > 12.f ||
            !std::isfinite(r.device.max_total_adaptive_boost_db) ||
            r.device.max_total_adaptive_boost_db < 0.f ||
            r.device.max_total_adaptive_boost_db > 12.f)
            return false;
        return true;
    }
};
} // namespace dsp
