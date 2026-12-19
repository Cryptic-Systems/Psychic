#ifdef NDEBUG
#undef NDEBUG
#endif

#include "audio/psychoacoustic/calibration.h"

#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>

using namespace dsp::psychoacoustic;

namespace {

template <std::size_t N>
void set_id(std::array<char, N>& destination, const char* source) {
    destination.fill('\0');
    std::size_t i = 0;
    while (source[i] != '\0' && i + 1u < N) {
        destination[i] = source[i];
        ++i;
    }
}

bool near(double a, double b, double tolerance = 1e-10) {
    return std::abs(a - b) <= tolerance;
}

CalibrationAnalysisConfig make_analysis() {
    CalibrationAnalysisConfig a{};
    set_id(a.tap_id, "post-mix-output");
    a.sample_rate_hz = 48000;
    a.fft_size = 2048;
    a.hop_size = 512;
    set_id(a.window_id, "hann-periodic-v1");
    set_id(a.bark_mapping_id, "zwicker-24-v1");
    return a;
}

CalibrationRuntimeContext make_context() {
    CalibrationRuntimeContext c{};
    c.analysis = make_analysis();
    set_id(c.route_id, "route-A");
    set_id(c.transducer_id, "transducer-A");
    set_id(c.channel_map_id, "stereo-LR");
    set_id(c.measurement_position_id, "position-reference");
    c.channel_count = 2;
    c.now_utc_seconds = 1800000000;
    c.required_state_confirmed = true;
    c.accepted_uncertainty_kind = UncertaintyKind::standard;
    c.maximum_accepted_uncertainty_db = 0.5;
    return c;
}

AcousticCalibrationProfile make_profile() {
    AcousticCalibrationProfile p{};
    set_id(p.profile_id, "fixture-profile-001");
    p.analysis = make_analysis();
    set_id(p.route_id, "route-A");
    set_id(p.transducer_id, "transducer-A");
    set_id(p.channel_map_id, "stereo-LR");
    set_id(p.measurement_position_id, "position-reference");
    set_id(p.reference_id, "reference-pair-001");
    set_id(p.instrument_id, "meter-001");
    p.uncertainty_db = 0.25;
    p.valid_from_utc_seconds = 1790000000;
    p.valid_until_utc_seconds = 1810000000;
    p.covered_bands[0] = (1u << 3) | (1u << 4);
    p.covered_bands[1] = (1u << 3) | (1u << 4);
    p.correction_db[0][3] = 94.0;
    p.correction_db[0][4] = 90.0;
    p.correction_db[1][3] = 96.0;
    p.correction_db[1][4] = 92.0;
    return p;
}

void test_digital_levels() {
    const DigitalLevel zero = pcm_rms_to_dbfs(0.0);
    assert(zero.status == DigitalLevelStatus::zero_power);

    const DigitalLevel full = pcm_rms_to_dbfs(1.0);
    assert(full.status == DigitalLevelStatus::valid);
    assert(near(full.dbfs, 0.0));

    const DigitalLevel half = pcm_rms_to_dbfs(0.5);
    assert(half.status == DigitalLevelStatus::valid);
    assert(near(half.dbfs, -6.020599913279624));

    const DigitalLevel bad_negative = pcm_rms_to_dbfs(-0.1);
    const DigitalLevel bad_high = pcm_rms_to_dbfs(1.01);
    const DigitalLevel bad_nan =
        pcm_rms_to_dbfs(std::numeric_limits<double>::quiet_NaN());
    assert(bad_negative.status == DigitalLevelStatus::invalid_input);
    assert(bad_high.status == DigitalLevelStatus::invalid_input);
    assert(bad_nan.status == DigitalLevelStatus::invalid_input);

    double constant[] = {1.0, 1.0, 1.0, 1.0};
    const DigitalLevel constant_level =
        pcm_samples_to_dbfs(constant, 4);
    assert(constant_level.status == DigitalLevelStatus::valid);
    assert(near(constant_level.dbfs, 0.0));

    double peak_one_sine[4096]{};
    constexpr double pi = 3.1415926535897932384626433832795;
    for (std::size_t i = 0; i < 4096; ++i) {
        peak_one_sine[i] = std::sin(2.0 * pi * 17.0 *
                                    static_cast<double>(i) / 4096.0);
    }
    const DigitalLevel sine_level =
        pcm_samples_to_dbfs(peak_one_sine, 4096);
    assert(sine_level.status == DigitalLevelStatus::valid);
    assert(near(sine_level.dbfs, -3.010299956639812, 1e-10));

    double invalid_samples[] = {0.0, 1.01};
    assert(pcm_samples_to_dbfs(invalid_samples, 2).status ==
           DigitalLevelStatus::invalid_input);
    assert(pcm_samples_to_dbfs(nullptr, 0).status ==
           DigitalLevelStatus::invalid_input);

    assert(mean_square_power_to_dbfs(0.0).status ==
           DigitalLevelStatus::zero_power);
    assert(near(mean_square_power_to_dbfs(0.25).dbfs,
                -6.020599913279624));
    assert(mean_square_power_to_dbfs(-1.0).status ==
           DigitalLevelStatus::invalid_input);
    assert(mean_square_power_to_dbfs(
               std::numeric_limits<double>::infinity()).status ==
           DigitalLevelStatus::invalid_input);
}

void test_reference_correction() {
    double correction = 123.0;
    assert(derive_calibration_correction(74.0, -20.0, correction));
    assert(near(correction, 94.0));
    assert(!derive_calibration_correction(
        std::numeric_limits<double>::quiet_NaN(), -20.0, correction));
    assert(correction == 0.0);
}

void test_profile_and_conversion() {
    AcousticCalibrationProfile profile = make_profile();
    CalibrationRuntimeContext context = make_context();

    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::valid);

    // Digital band power 0.01 is -20 dBFS power; channel 0/band 3
    // has a fixture correction of +94 dB, yielding 74 dB SPL.
    const CalibratedBandLevel left =
        calibrate_bark_band_power_to_spl(0.01, 0, 3, profile, context);
    assert(left.status == CalibrationStatus::valid);
    assert(near(left.spl_db, 74.0));
    const CalibratedDigitalBandLevel inverse =
        spl_to_bark_band_power_dbfs(74.0, 0, 3, profile, context);
    assert(inverse.status == CalibrationStatus::valid);
    assert(near(inverse.dbfs_power, -20.0));
    assert(spl_to_bark_band_power_dbfs(74.0, 0, 5, profile, context).status ==
           CalibrationStatus::insufficient_frequency_coverage);

    // Channel and band corrections remain isolated.
    const CalibratedBandLevel right =
        calibrate_bark_band_power_to_spl(0.01, 1, 3, profile, context);
    const CalibratedBandLevel adjacent =
        calibrate_bark_band_power_to_spl(0.01, 0, 4, profile, context);
    assert(right.status == CalibrationStatus::valid);
    assert(adjacent.status == CalibrationStatus::valid);
    assert(near(right.spl_db, 76.0));
    assert(near(adjacent.spl_db, 70.0));

    assert(calibrate_bark_band_power_to_spl(0.01, 0, 5,
               profile, context).status ==
           CalibrationStatus::insufficient_frequency_coverage);
    assert(calibrate_bark_band_power_to_spl(0.0, 0, 3,
               profile, context).status == CalibrationStatus::unavailable);
    assert(calibrate_bark_band_power_to_spl(-1.0, 0, 3,
               profile, context).status ==
           CalibrationStatus::invalid_measurement);
    assert(calibrate_bark_band_power_to_spl(1.01, 0, 3,
               profile, context).status ==
           CalibrationStatus::invalid_measurement);
    assert(calibrate_bark_band_power_to_spl(0.01, 8, 3,
               profile, context).status ==
           CalibrationStatus::invalid_measurement);
}

void test_fail_closed_validation() {
    const AcousticCalibrationProfile valid_profile = make_profile();
    CalibrationRuntimeContext context = make_context();
    AcousticCalibrationProfile profile = valid_profile;

    context.required_state_confirmed = false;
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::validity_unconfirmed);
    context = make_context();

    context.now_utc_seconds = profile.valid_until_utc_seconds + 1;
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::stale);
    context = make_context();

    set_id(context.route_id, "different-route");
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::incompatible_route);
    context = make_context();

    context.analysis.fft_size = 4096;
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::incompatible_analysis_config);
    context = make_context();

    profile.schema_version += 1;
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::invalid_measurement);
    profile = valid_profile;

    profile.uncertainty_db = 0.75;
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::uncertainty_exceeded);
    profile = valid_profile;
    profile.uncertainty_kind = UncertaintyKind::expanded;
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::validity_unconfirmed);
    profile = valid_profile;

    profile.correction_db[0][3] =
        std::numeric_limits<double>::quiet_NaN();
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::invalid_measurement);
    profile = valid_profile;

    profile.covered_bands[0] |= (1u << 31);
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::invalid_measurement);
    profile = valid_profile;

    profile.route_id.fill('\0');
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::invalid_measurement);

    profile = valid_profile;
    context = make_context();
    const CalibratedBandLevel out_of_domain =
        calibrate_bark_band_power_to_spl(1.01, 0, 3, profile, context);
    assert(out_of_domain.status == CalibrationStatus::invalid_measurement);

    profile = valid_profile;
    context = make_context();
    context.channel_count = 0;
    assert(validate_acoustic_calibration_profile(profile, context) ==
           CalibrationStatus::invalid_measurement);
}

} // namespace

int main() {
    test_digital_levels();
    test_reference_correction();
    test_profile_and_conversion();
    test_fail_closed_validation();
    return 0;
}
