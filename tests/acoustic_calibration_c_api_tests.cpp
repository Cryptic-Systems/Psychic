#include "dsp_engine.h"

#include <cassert>
#include <cmath>
#include <limits>

int main() {
    auto* session = dsp_acoustic_calibration_create();
    assert(session != nullptr);

    const float target[DSP_ACOUSTIC_CALIBRATION_BAND_COUNT] = {};
    DspDeviceAcousticCalibration output{};

    assert(dsp_acoustic_calibration_finalize(session, target, 0xA11CEu, &output)
           == DSP_ERR_INVALID_ARG);

    DspAcousticCalibrationMeasurement measurement{};
    measurement.confidence = 0.9f;
    measurement.route_identity = 0xA11CEu;
    for (float& value : measurement.measured_band_db) value = -2.f;

    assert(dsp_acoustic_calibration_add_measurement(session, &measurement) == DSP_OK);
    assert(dsp_acoustic_calibration_add_measurement(session, &measurement) == DSP_OK);
    assert(dsp_acoustic_calibration_finalize(session, target, 0xA11CEu, &output)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_acoustic_calibration_add_measurement(session, &measurement) == DSP_OK);
    assert(dsp_acoustic_calibration_finalize(session, target, 0xA11CEu, &output)
           == DSP_OK);

    auto mixed_route = measurement;
    mixed_route.route_identity = 0xBEEFu;
    assert(dsp_acoustic_calibration_add_measurement(session, &mixed_route)
           == DSP_ERR_INVALID_ARG);

    assert(output.valid == 1);
    assert(output.measurement_count == 3);
    assert(output.route_identity == 0xA11CEu);
    assert(output.confidence >= 0.5f);
    for (float correction : output.correction_db)
        assert(std::fabs(correction - 2.f) < 0.001f);

    assert(dsp_device_acoustic_calibration_validate(&output, 0xA11CEu) == DSP_OK);
    auto malformed_flag = output;
    malformed_flag.valid = 2;
    assert(dsp_device_acoustic_calibration_validate(&malformed_flag, 0xA11CEu)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_device_acoustic_calibration_validate(&output, 0xBEEFu)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_acoustic_calibration_finalize(session, target, 0xBEEFu, &output)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_device_acoustic_calibration_validate(&output, 0)
           == DSP_ERR_INVALID_ARG);

    // Invalid sweeps do not corrupt the accumulated session.
    measurement.measured_band_db[4] = std::numeric_limits<float>::quiet_NaN();
    assert(dsp_acoustic_calibration_add_measurement(session, &measurement)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_acoustic_calibration_finalize(session, target, 0xA11CEu, &output)
           == DSP_OK);

    // Failed finalization leaves the caller's output untouched.
    const auto previous = output;
    assert(dsp_acoustic_calibration_finalize(session, target, 0, &output)
           == DSP_ERR_INVALID_ARG);
    assert(output.route_identity == previous.route_identity);
    assert(output.correction_db[0] == previous.correction_db[0]);

    assert(dsp_acoustic_calibration_reset(session) == DSP_OK);
    assert(dsp_acoustic_calibration_finalize(session, target, 0xA11CEu, &output)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_acoustic_calibration_reset(nullptr) == DSP_ERR_INVALID_ARG);
    assert(dsp_acoustic_calibration_add_measurement(nullptr, &measurement)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_acoustic_calibration_finalize(nullptr, target, 1, &output)
           == DSP_ERR_INVALID_ARG);
    assert(dsp_acoustic_calibration_finalize(session, target, 1, nullptr)
           == DSP_ERR_INVALID_ARG);

    dsp_acoustic_calibration_destroy(session);
    dsp_acoustic_calibration_destroy(nullptr);
    return 0;
}
