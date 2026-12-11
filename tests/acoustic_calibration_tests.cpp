#include "core/acoustic_calibration.h"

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
    m.measured_band_db = {{-4.f,-3.f,-2.f,-1.f,1.f,2.f,3.f,4.f}};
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
    low.measured_band_db.fill(-20.f);
    AcousticCalibrationMeasurement middle{};
    middle.confidence = 0.8f;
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
    return 0;
}
