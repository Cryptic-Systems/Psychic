#include "core/acoustic_calibration.h"
#include "core/adaptive_eq_planner.h"

#include <array>
#include <cassert>
#include <cmath>
#include <limits>

using namespace dsp;

int main() {
    const std::array<float, 8> target{{0.f,0.f,0.f,0.f,0.f,0.f,0.f,0.f}};
    AcousticCalibrationSession session{};
    DeviceAcousticCalibration output{};

    // A session cannot finalize before the minimum number of independent sweeps.
    assert(!session.finalize(target, 0xA11CEu, output));

    AcousticCalibrationMeasurement m{};
    m.confidence = 0.9f;
    m.route_identity = 0xA11CEu;
    m.measured_band_db = {{-4.f,-3.f,-2.f,-1.f,1.f,2.f,3.f,4.f}};

    auto unbound_measurement = m;
    unbound_measurement.route_identity = 0;
    assert(!session.add_measurement(unbound_measurement));
    assert(session.measurement_count() == 0);
    assert(session.add_measurement(m));
    assert(!session.finalize(target, 0xA11CEu, output));

    // Median aggregation resists one anomalous sweep without letting it dominate.
    auto outlier = m;
    outlier.measured_band_db[0] = 20.f;
    assert(session.add_measurement(outlier));
    assert(session.add_measurement(m));
    assert(session.finalize(target, 0xA11CEu, output));
    assert(output.valid && output.measurement_count == 3);
    assert(output.route_identity == 0xA11CEu);
    assert(output.confidence >= 0.5f);
    assert(std::fabs(output.correction_db[0] - 4.f) < 0.001f);
    assert(std::fabs(output.correction_db[7] + 4.f) < 0.001f);
    assert(OutputDeviceIntelligence::valid_calibration(output));

    // Exercise the complete measurement -> route resolution -> adaptive EQ path.
    AcousticCalibrationSession integrated_session{};
    AcousticCalibrationMeasurement integrated_measurement{};
    integrated_measurement.confidence = 0.9f;
    integrated_measurement.route_identity = 0xCA11B4u;
    integrated_measurement.measured_band_db.fill(-2.f);
    assert(integrated_session.add_measurement(integrated_measurement));
    assert(integrated_session.add_measurement(integrated_measurement));
    assert(integrated_session.add_measurement(integrated_measurement));
    DeviceAcousticCalibration integrated_calibration{};
    constexpr uint64_t kMeasuredRoute = 0xCA11B4u;
    assert(integrated_session.finalize(target, kMeasuredRoute, integrated_calibration));

    OutputDeviceRequest device_request{};
    device_request.detected_kind = OutputDeviceKind::WiredHeadphones;
    device_request.detection_confidence = 0.9f;
    device_request.route_identity = kMeasuredRoute;
    device_request.calibration = integrated_calibration;
    const auto resolved_device = OutputDeviceIntelligence::resolve(device_request);
    assert(resolved_device.acoustically_calibrated);
    assert(!resolved_device.calibration_rejected);

    AdaptiveEqRequest eq_request{};
    eq_request.analysis.spectral_confidence = 1.f;
    eq_request.analysis.band_prominence_db.fill(0.f);
    eq_request.analysis.band_rms_db.fill(-20.f);
    eq_request.device = resolved_device;
    eq_request.available_headroom_db = 5.f;
    const auto integrated_plan = AdaptiveEqPlanner::plan(eq_request);
    assert(integrated_plan.valid);
    assert(integrated_plan.gain_db[17] > 0.f);

    // Changing the selected route rejects the calibration before it reaches EQ.
    device_request.route_identity = 0xCA11B5u;
    eq_request.device = OutputDeviceIntelligence::resolve(device_request);
    assert(!eq_request.device.acoustically_calibrated);
    assert(eq_request.device.calibration_rejected);
    const auto stale_plan = AdaptiveEqPlanner::plan(eq_request);
    assert((stale_plan.status & kAdaptiveEqCalibrationRejected) != 0);
    assert(stale_plan.gain_db[17] == 0.f);

    // Invalid input is rejected atomically; count and previous result remain intact.
    auto invalid = m;
    invalid.measured_band_db[3] = std::numeric_limits<float>::quiet_NaN();
    assert(!session.add_measurement(invalid));
    assert(session.measurement_count() == 3);

    // Corrections are bounded even when measured response is far from target.
    AcousticCalibrationSession bounded{};
    m.measured_band_db.fill(-80.f);
    assert(bounded.add_measurement(m));
    assert(bounded.add_measurement(m));
    assert(bounded.add_measurement(m));
    assert(bounded.finalize(target, 0xA11CEu, output));
    for (float correction : output.correction_db)
        assert(correction == AcousticCalibrationSession::kMaximumCorrectionDb);

    // Excessively inconsistent sweeps do not produce a calibration.
    AcousticCalibrationSession inconsistent{};
    AcousticCalibrationMeasurement low{}, high{};
    low.confidence = high.confidence = 0.8f;
    low.route_identity = high.route_identity = 0xA11CEu;
    low.measured_band_db.fill(-20.f);
    AcousticCalibrationMeasurement middle{};
    middle.confidence = 0.8f;
    middle.route_identity = 0xA11CEu;
    middle.measured_band_db.fill(-10.f);
    high.measured_band_db.fill(0.f);
    assert(inconsistent.add_measurement(low));
    assert(inconsistent.add_measurement(middle));
    assert(inconsistent.add_measurement(high));
    DeviceAcousticCalibration untouched{};
    untouched.valid = true;
    assert(!inconsistent.finalize(target, 0xA11CEu, untouched));
    assert(untouched.valid); // failed finalize never partially overwrites output

    // Invalid target data is rejected.
    auto bad_target = target;
    bad_target[2] = std::numeric_limits<float>::infinity();
    assert(!session.finalize(bad_target, 0xA11CEu, output));

    // Session is reusable after reset.
    assert(!session.finalize(target, 0, output)); // unbound route is never applicable

    session.reset();
    assert(session.measurement_count() == 0);
    assert(!session.finalize(target, 0xA11CEu, output));

    // Fixed-capacity sessions accept exactly the documented maximum.
    AcousticCalibrationSession capacity{};
    AcousticCalibrationMeasurement stable{};
    stable.confidence = 0.9f;
    stable.route_identity = 0xA11CEu;
    for (std::size_t i = 0; i < AcousticCalibrationSession::kMaximumMeasurements; ++i)
        assert(capacity.add_measurement(stable));
    assert(capacity.measurement_count() == AcousticCalibrationSession::kMaximumMeasurements);
    assert(!capacity.add_measurement(stable));

    // A route switch invalidates the current sweep sequence.
    AcousticCalibrationSession route_bound{};
    auto first_route = stable;
    first_route.route_identity = 0x111u;
    auto second_route = stable;
    second_route.route_identity = 0x222u;
    assert(route_bound.add_measurement(first_route));
    assert(!route_bound.add_measurement(second_route));
    assert(!route_bound.finalize(target, 0x222u, output));
    route_bound.reset();
    assert(route_bound.add_measurement(second_route));
    assert(capacity.measurement_count() == AcousticCalibrationSession::kMaximumMeasurements);
    return 0;
}
