#ifndef DSP_PSYCHOACOUSTIC_CALIBRATION_H
#define DSP_PSYCHOACOUSTIC_CALIBRATION_H

#include "audio/psychoacoustic/bark_bands.h"

#include <array>
#include <cstddef>
#include <cstdint>

namespace dsp::psychoacoustic {

constexpr std::size_t kCalibrationMaxChannels = 8;
constexpr std::size_t kCalibrationIdCapacity = 64;
constexpr std::uint32_t kAcousticCalibrationSchemaVersion = 1;

enum class DigitalLevelStatus : std::uint8_t {
    valid,
    zero_power,
    invalid_input
};

struct DigitalLevel {
    double dbfs = 0.0;
    DigitalLevelStatus status = DigitalLevelStatus::invalid_input;
};

// RMS amplitude referenced to normalized PCM full scale 1.0.
// A peak-1 sine is therefore approximately -3.0103 dBFS RMS.
DigitalLevel pcm_rms_to_dbfs(double rms) noexcept;

// Computes RMS over caller-owned normalized PCM. Empty, non-finite, or
// out-of-range samples are rejected. No allocation or I/O.
DigitalLevel pcm_samples_to_dbfs(const double* samples,
                                 std::size_t sample_count) noexcept;

// Mean-square power referenced to 1.0. This is power dBFS, not amplitude dBFS.
DigitalLevel mean_square_power_to_dbfs(double power) noexcept;

enum class CalibrationStatus : std::uint8_t {
    valid,
    unavailable,
    invalid_measurement,
    stale,
    incompatible_route,
    incompatible_analysis_config,
    insufficient_frequency_coverage,
    validity_unconfirmed,
    uncertainty_exceeded
};

enum class DigitalReferenceConvention : std::uint8_t {
    normalized_pcm_rms_and_mean_square_v1 = 1
};

enum class UncertaintyKind : std::uint8_t {
    standard,
    expanded,
    bounded
};

struct CalibrationAnalysisConfig {
    std::array<char, kCalibrationIdCapacity> tap_id{};
    std::uint32_t sample_rate_hz = 0;
    std::uint32_t fft_size = 0;
    std::uint32_t hop_size = 0;
    std::array<char, kCalibrationIdCapacity> window_id{};
    std::array<char, kCalibrationIdCapacity> bark_mapping_id{};
    DigitalReferenceConvention convention =
        DigitalReferenceConvention::normalized_pcm_rms_and_mean_square_v1;
};

struct CalibrationRuntimeContext {
    CalibrationAnalysisConfig analysis{};
    std::array<char, kCalibrationIdCapacity> route_id{};
    std::array<char, kCalibrationIdCapacity> transducer_id{};
    std::array<char, kCalibrationIdCapacity> channel_map_id{};
    std::array<char, kCalibrationIdCapacity> measurement_position_id{};
    std::uint32_t channel_count = 0;
    std::int64_t now_utc_seconds = 0;
    bool required_state_confirmed = false;
    UncertaintyKind accepted_uncertainty_kind = UncertaintyKind::standard;
    double maximum_accepted_uncertainty_db = 0.0;
};

struct AcousticCalibrationProfile {
    std::uint32_t schema_version = kAcousticCalibrationSchemaVersion;
    std::array<char, kCalibrationIdCapacity> profile_id{};
    CalibrationAnalysisConfig analysis{};
    std::array<char, kCalibrationIdCapacity> route_id{};
    std::array<char, kCalibrationIdCapacity> transducer_id{};
    std::array<char, kCalibrationIdCapacity> channel_map_id{};
    std::array<char, kCalibrationIdCapacity> measurement_position_id{};
    std::array<char, kCalibrationIdCapacity> reference_id{};
    std::array<char, kCalibrationIdCapacity> instrument_id{};

    // The correction is L_reference,SPL - L_reference,dBFS. Values are
    // supplied by a measurement procedure; this module does not create them.
    std::array<std::array<double, kBarkBandCount>, kCalibrationMaxChannels>
        correction_db{};
    std::array<std::uint32_t, kCalibrationMaxChannels> covered_bands{};

    double uncertainty_db = 0.0;
    UncertaintyKind uncertainty_kind = UncertaintyKind::standard;
    std::int64_t valid_from_utc_seconds = 0;
    std::int64_t valid_until_utc_seconds = 0;
};

struct CalibratedBandLevel {
    double spl_db = 0.0;
    CalibrationStatus status = CalibrationStatus::unavailable;
};

struct CalibratedDigitalBandLevel {
    double dbfs_power = 0.0;
    CalibrationStatus status = CalibrationStatus::unavailable;
};

// Derives a correction from an explicit reference pair. No device preset or
// assumed acoustic level is introduced.
bool derive_calibration_correction(double reference_spl_db,
                                   double reference_power_dbfs,
                                   double& correction_db) noexcept;

// Validates a fixed-size metadata profile against caller-supplied runtime
// evidence. Unknown runtime state fails closed. This is a pure host-side
// operation; callers must not invoke it from an audio callback.
CalibrationStatus validate_acoustic_calibration_profile(
    const AcousticCalibrationProfile& profile,
    const CalibrationRuntimeContext& context) noexcept;

// Converts one channel/band digital mean-square power to SPL only after the
// entire profile/runtime context validates and that exact band is covered.
// Zero power is reported as unavailable rather than a fabricated SPL floor.
// Inverse mapping for a supplied SPL value. The returned DigitalLevel::dbfs
// field is a mean-square power dBFS value; no linear-power floor is applied.
CalibratedDigitalBandLevel spl_to_bark_band_power_dbfs(
    double spl_db,
    std::size_t channel,
    std::size_t band,
    const AcousticCalibrationProfile& profile,
    const CalibrationRuntimeContext& context) noexcept;

CalibratedBandLevel calibrate_bark_band_power_to_spl(
    double band_mean_square_power,
    std::size_t channel,
    std::size_t band,
    const AcousticCalibrationProfile& profile,
    const CalibrationRuntimeContext& context) noexcept;

} // namespace dsp::psychoacoustic

#endif
