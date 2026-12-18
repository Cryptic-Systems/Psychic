#include "audio/psychoacoustic/calibration.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace dsp::psychoacoustic {
namespace {

template <std::size_t N>
bool has_identifier(const std::array<char, N>& value) noexcept {
    bool nonempty = false;
    bool terminated = false;
    for (char c : value) {
        if (c == '\0') {
            terminated = true;
            break;
        }
        nonempty = true;
    }
    return nonempty && terminated;
}

template <std::size_t N>
bool same_identifier(const std::array<char, N>& a,
                     const std::array<char, N>& b) noexcept {
    return a == b;
}

bool valid_analysis(const CalibrationAnalysisConfig& value) noexcept {
    return has_identifier(value.tap_id) &&
           has_identifier(value.window_id) &&
           has_identifier(value.bark_mapping_id) &&
           value.sample_rate_hz > 0u &&
           value.fft_size >= 2u && (value.fft_size % 2u) == 0u &&
           value.hop_size > 0u && value.hop_size <= value.fft_size &&
           value.convention ==
               DigitalReferenceConvention::normalized_pcm_rms_and_mean_square_v1;
}

bool same_analysis(const CalibrationAnalysisConfig& a,
                   const CalibrationAnalysisConfig& b) noexcept {
    return same_identifier(a.tap_id, b.tap_id) &&
           a.sample_rate_hz == b.sample_rate_hz &&
           a.fft_size == b.fft_size &&
           a.hop_size == b.hop_size &&
           same_identifier(a.window_id, b.window_id) &&
           same_identifier(a.bark_mapping_id, b.bark_mapping_id) &&
           a.convention == b.convention;
}

} // namespace

DigitalLevel pcm_rms_to_dbfs(double rms) noexcept {
    if (!std::isfinite(rms) || rms < 0.0 || rms > 1.0) {
        return {0.0, DigitalLevelStatus::invalid_input};
    }
    if (rms == 0.0) return {0.0, DigitalLevelStatus::zero_power};
    return {20.0 * std::log10(rms), DigitalLevelStatus::valid};
}

DigitalLevel pcm_samples_to_dbfs(const double* samples,
                                 std::size_t sample_count) noexcept {
    if (samples == nullptr || sample_count == 0u) {
        return {0.0, DigitalLevelStatus::invalid_input};
    }

    long double sum_squares = 0.0L;
    for (std::size_t i = 0; i < sample_count; ++i) {
        const double sample = samples[i];
        if (!std::isfinite(sample) || sample < -1.0 || sample > 1.0) {
            return {0.0, DigitalLevelStatus::invalid_input};
        }
        const long double value = static_cast<long double>(sample);
        sum_squares += value * value;
    }

    const long double mean_square =
        sum_squares / static_cast<long double>(sample_count);
    const double rms = std::sqrt(static_cast<double>(mean_square));
    return pcm_rms_to_dbfs(rms);
}

DigitalLevel mean_square_power_to_dbfs(double power) noexcept {
    if (!std::isfinite(power) || power < 0.0) {
        return {0.0, DigitalLevelStatus::invalid_input};
    }
    if (power == 0.0) return {0.0, DigitalLevelStatus::zero_power};
    return {10.0 * std::log10(power), DigitalLevelStatus::valid};
}

bool derive_calibration_correction(double reference_spl_db,
                                   double reference_power_dbfs,
                                   double& correction_db) noexcept {
    correction_db = 0.0;
    if (!std::isfinite(reference_spl_db) ||
        !std::isfinite(reference_power_dbfs)) {
        return false;
    }
    const double correction = reference_spl_db - reference_power_dbfs;
    if (!std::isfinite(correction)) return false;
    correction_db = correction;
    return true;
}

CalibrationStatus validate_acoustic_calibration_profile(
    const AcousticCalibrationProfile& profile,
    const CalibrationRuntimeContext& context) noexcept {
    if (!context.required_state_confirmed) {
        return CalibrationStatus::validity_unconfirmed;
    }

    if (profile.schema_version != kAcousticCalibrationSchemaVersion ||
        !has_identifier(profile.profile_id) ||
        !has_identifier(profile.reference_id) ||
        !has_identifier(profile.instrument_id) ||
        !has_identifier(profile.route_id) ||
        !has_identifier(profile.transducer_id) ||
        !has_identifier(profile.channel_map_id) ||
        !has_identifier(profile.measurement_position_id) ||
        !valid_analysis(profile.analysis) ||
        !std::isfinite(profile.uncertainty_db) ||
        profile.uncertainty_db < 0.0 ||
        !std::isfinite(context.maximum_accepted_uncertainty_db) ||
        context.maximum_accepted_uncertainty_db < 0.0 ||
        (profile.uncertainty_kind != UncertaintyKind::standard &&
         profile.uncertainty_kind != UncertaintyKind::expanded &&
         profile.uncertainty_kind != UncertaintyKind::bounded) ||
        profile.valid_from_utc_seconds <= 0 ||
        profile.valid_until_utc_seconds <= profile.valid_from_utc_seconds) {
        return CalibrationStatus::invalid_measurement;
    }

    if (context.channel_count == 0u ||
        context.channel_count > kCalibrationMaxChannels ||
        !has_identifier(context.route_id) ||
        !has_identifier(context.transducer_id) ||
        !has_identifier(context.channel_map_id) ||
        !has_identifier(context.measurement_position_id) ||
        !valid_analysis(context.analysis)) {
        return CalibrationStatus::invalid_measurement;
    }

    if (context.now_utc_seconds <= 0 ||
        context.now_utc_seconds < profile.valid_from_utc_seconds ||
        context.now_utc_seconds > profile.valid_until_utc_seconds) {
        return CalibrationStatus::stale;
    }

    if (!same_identifier(profile.route_id, context.route_id) ||
        !same_identifier(profile.transducer_id, context.transducer_id) ||
        !same_identifier(profile.channel_map_id, context.channel_map_id) ||
        !same_identifier(profile.measurement_position_id,
                         context.measurement_position_id) ||
        context.channel_count > kCalibrationMaxChannels) {
        return CalibrationStatus::incompatible_route;
    }

    if (!same_analysis(profile.analysis, context.analysis)) {
        return CalibrationStatus::incompatible_analysis_config;
    }

    if (profile.uncertainty_kind != context.accepted_uncertainty_kind) {
        return CalibrationStatus::validity_unconfirmed;
    }
    if (profile.uncertainty_db > context.maximum_accepted_uncertainty_db) {
        return CalibrationStatus::uncertainty_exceeded;
    }

    constexpr std::uint32_t all_bands =
        (std::uint32_t{1} << kBarkBandCount) - 1u;
    for (std::size_t channel = 0; channel < context.channel_count; ++channel) {
        if ((profile.covered_bands[channel] & ~all_bands) != 0u) {
            return CalibrationStatus::invalid_measurement;
        }
        for (std::size_t band = 0; band < kBarkBandCount; ++band) {
            if ((profile.covered_bands[channel] & (std::uint32_t{1} << band)) != 0u &&
                !std::isfinite(profile.correction_db[channel][band])) {
                return CalibrationStatus::invalid_measurement;
            }
        }
    }

    return CalibrationStatus::valid;
}

CalibratedDigitalBandLevel spl_to_bark_band_power_dbfs(
    double spl_db,
    std::size_t channel,
    std::size_t band,
    const AcousticCalibrationProfile& profile,
    const CalibrationRuntimeContext& context) noexcept {
    CalibratedDigitalBandLevel result{};
    if (!std::isfinite(spl_db) || channel >= context.channel_count ||
        channel >= kCalibrationMaxChannels || band >= kBarkBandCount) {
        result.status = CalibrationStatus::invalid_measurement;
        return result;
    }

    const CalibrationStatus profile_status =
        validate_acoustic_calibration_profile(profile, context);
    if (profile_status != CalibrationStatus::valid) {
        result.status = profile_status;
        return result;
    }

    const std::uint32_t band_bit = std::uint32_t{1} << band;
    if ((profile.covered_bands[channel] & band_bit) == 0u) {
        result.status = CalibrationStatus::insufficient_frequency_coverage;
        return result;
    }

    const double dbfs = spl_db - profile.correction_db[channel][band];
    if (!std::isfinite(dbfs)) {
        result.status = CalibrationStatus::invalid_measurement;
        return result;
    }
    result.dbfs_power = dbfs;
    result.status = CalibrationStatus::valid;
    return result;
}

CalibratedBandLevel calibrate_bark_band_power_to_spl(
    double band_mean_square_power,
    std::size_t channel,
    std::size_t band,
    const AcousticCalibrationProfile& profile,
    const CalibrationRuntimeContext& context) noexcept {
    CalibratedBandLevel result{};
    // Bark-band mean-square power from normalized PCM cannot exceed the
    // full-scale mean-square reference of 1.0 (Parseval-consistent input).
    if (!std::isfinite(band_mean_square_power) || band_mean_square_power < 0.0 ||
        band_mean_square_power > 1.0 ||
        channel >= context.channel_count || channel >= kCalibrationMaxChannels ||
        band >= kBarkBandCount) {
        result.status = CalibrationStatus::invalid_measurement;
        return result;
    }

    const CalibrationStatus profile_status =
        validate_acoustic_calibration_profile(profile, context);
    if (profile_status != CalibrationStatus::valid) {
        result.status = profile_status;
        return result;
    }

    if (band_mean_square_power == 0.0) {
        result.status = CalibrationStatus::unavailable;
        return result;
    }

    const std::uint32_t band_bit = std::uint32_t{1} << band;
    if ((profile.covered_bands[channel] & band_bit) == 0u) {
        result.status = CalibrationStatus::insufficient_frequency_coverage;
        return result;
    }

    const double digital_dbfs = 10.0 * std::log10(band_mean_square_power);
    const double spl = digital_dbfs + profile.correction_db[channel][band];
    if (!std::isfinite(digital_dbfs) || !std::isfinite(spl)) {
        result.status = CalibrationStatus::invalid_measurement;
        return result;
    }

    result.spl_db = spl;
    result.status = CalibrationStatus::valid;
    return result;
}

} // namespace dsp::psychoacoustic
