#include "psychoacoustic_binaural_cues.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>

namespace dsp::psychoacoustic::research {
namespace {

bool valid_common(const BinauralPairedInput& in,
                  const BinauralCueConfig& cfg) noexcept {
    if (!std::isfinite(cfg.minimum_mean_square) ||
        cfg.minimum_mean_square < 0.0 ||
        !std::isfinite(cfg.minimum_itd_peak_correlation) ||
        cfg.minimum_itd_peak_correlation < 0.0 ||
        cfg.minimum_itd_peak_correlation > 1.0 ||
        !std::isfinite(cfg.itd_ambiguity_ratio) ||
        cfg.itd_ambiguity_ratio < 0.0 || cfg.itd_ambiguity_ratio > 1.0) {
        return false;
    }
    BinauralInputValidation validation{};
    BinauralInputConfig input_config{};
    return validate_binaural_input(in, input_config, validation) &&
           validation.status == BinauralInputStatus::valid;
}

double mean_square(const float* x, std::size_t n) noexcept {
    double sum = 0.0;
    for (std::size_t i = 0; i < n; ++i) {
        const double v = static_cast<double>(x[i]);
        sum += v * v;
    }
    return sum / static_cast<double>(n);
}

double normalized_centered_correlation(const float* left,
                                       const float* right,
                                       std::size_t left_start,
                                       std::size_t right_start,
                                       std::size_t count) noexcept {
    double mean_left = 0.0, mean_right = 0.0;
    for (std::size_t i = 0; i < count; ++i) {
        mean_left += left[left_start + i];
        mean_right += right[right_start + i];
    }
    mean_left /= static_cast<double>(count);
    mean_right /= static_cast<double>(count);
    double cross = 0.0, left_energy = 0.0, right_energy = 0.0;
    for (std::size_t i = 0; i < count; ++i) {
        const double l = static_cast<double>(left[left_start + i]) - mean_left;
        const double r = static_cast<double>(right[right_start + i]) - mean_right;
        cross += l * r;
        left_energy += l * l;
        right_energy += r * r;
    }
    const double denominator = std::sqrt(left_energy * right_energy);
    if (!(denominator > 0.0) || !std::isfinite(denominator)) return 0.0;
    return std::max(-1.0, std::min(1.0, cross / denominator));
}

double itd_correlation_at(const BinauralPairedInput& input, int lag) noexcept {
    const std::size_t left_start = lag < 0
        ? static_cast<std::size_t>(-lag) : 0u;
    const std::size_t right_start = lag > 0
        ? static_cast<std::size_t>(lag) : 0u;
    const std::size_t count = input.frame_count -
        static_cast<std::size_t>(lag < 0 ? -lag : lag);
    if (count < 4u) return 0.0;
    return normalized_centered_correlation(input.left_samples,
        input.right_samples, left_start, right_start, count);
}
} // namespace

bool estimate_binaural_ild(const BinauralPairedInput& input,
                           const BinauralCueConfig& config,
                           BinauralIldResult& output) noexcept {
    output = BinauralIldResult{};
    if (!valid_common(input, config)) {
        output.status = BinauralCueStatus::invalid_input;
        return false;
    }
    output.left_mean_square = mean_square(input.left_samples, input.frame_count);
    output.right_mean_square = mean_square(input.right_samples, input.frame_count);
    if (!std::isfinite(output.left_mean_square) ||
        !std::isfinite(output.right_mean_square)) {
        output.status = BinauralCueStatus::numerical_failure;
        return false;
    }
    if (output.left_mean_square <= config.minimum_mean_square ||
        output.right_mean_square <= config.minimum_mean_square) {
        output.status = BinauralCueStatus::low_energy;
        return false;
    }
    // Difference of logarithms avoids overflow in the intermediate ratio.
    output.ild_db = (10.0 / std::log(10.0)) *
        (std::log(output.left_mean_square) -
         std::log(output.right_mean_square));
    if (!std::isfinite(output.ild_db)) {
        output.status = BinauralCueStatus::numerical_failure;
        return false;
    }
    output.status = BinauralCueStatus::valid;
    return true;
}

bool estimate_binaural_itd(const BinauralPairedInput& input,
                           const BinauralCueConfig& config,
                           BinauralItdResult& output) noexcept {
    output = BinauralItdResult{};
    if (!valid_common(input, config)) {
        output.status = BinauralCueStatus::invalid_input;
        return false;
    }
    if (input.frame_count < 8u) {
        output.status = BinauralCueStatus::insufficient_data;
        return false;
    }
    const double left_power = mean_square(input.left_samples, input.frame_count);
    const double right_power = mean_square(input.right_samples, input.frame_count);
    if (!std::isfinite(left_power) || !std::isfinite(right_power)) {
        output.status = BinauralCueStatus::numerical_failure;
        return false;
    }
    if (left_power <= config.minimum_mean_square ||
        right_power <= config.minimum_mean_square) {
        output.status = BinauralCueStatus::low_energy;
        return false;
    }
    const std::size_t max_lag = std::min(
        std::min(config.maximum_itd_lag_samples, input.frame_count - 2u),
        static_cast<std::size_t>(std::numeric_limits<int>::max() - 1));
    if (max_lag == 0u) {
        output.status = BinauralCueStatus::insufficient_data;
        return false;
    }

    double best_abs = -1.0;
    double best_signed = 0.0;
    int best_lag = 0;
    for (int lag = -static_cast<int>(max_lag);
         lag <= static_cast<int>(max_lag); ++lag) {
        const double corr = itd_correlation_at(input, lag);
        const double magnitude = std::fabs(corr);
        if (magnitude > best_abs) {
            best_abs = magnitude;
            best_signed = corr;
            best_lag = lag;
        }
    }
    // A second pass excludes the winning peak and its immediate neighbors.
    // This catches periodic/multi-peaked ambiguity without allocating storage.
    double second_abs = -1.0;
    for (int lag = -static_cast<int>(max_lag);
         lag <= static_cast<int>(max_lag); ++lag) {
        if (std::abs(lag - best_lag) <= 1) continue;
        second_abs = std::max(second_abs,
                              std::fabs(itd_correlation_at(input, lag)));
    }
    if (best_abs < config.minimum_itd_peak_correlation) {
        output.status = BinauralCueStatus::weak_correlation;
        return false;
    }
    if (second_abs >= best_abs * config.itd_ambiguity_ratio) {
        output.status = BinauralCueStatus::ambiguous_peak;
        return false;
    }
    output.lag_samples = best_lag;
    output.signed_channel_start_offset_seconds =
        input.right_start_time_seconds - input.left_start_time_seconds;
    const double sample_rate = 0.5 * input.left_sample_rate_hz +
                               0.5 * input.right_sample_rate_hz;
    output.delay_seconds = static_cast<double>(best_lag) / sample_rate;

    // Three-point parabolic refinement of the absolute correlation peak.
    // Keep the integer estimate valid when the peak is at a search boundary
    // or the local curvature is unsuitable; never extrapolate beyond +/-0.5.
    if (best_lag > -static_cast<int>(max_lag) &&
        best_lag < static_cast<int>(max_lag)) {
        const double y_left = std::fabs(itd_correlation_at(input, best_lag - 1));
        const double y_peak = best_abs;
        const double y_right = std::fabs(itd_correlation_at(input, best_lag + 1));
        const double curvature = y_left - 2.0 * y_peak + y_right;
        if (std::isfinite(curvature) && curvature < -1.0e-12) {
            const double delta = 0.5 * (y_left - y_right) / curvature;
            if (std::isfinite(delta) && std::fabs(delta) <= 0.5) {
                output.fractional_lag_samples =
                    static_cast<double>(best_lag) + delta;
                output.fractional_delay_seconds =
                    output.fractional_lag_samples / sample_rate;
                output.fractional_refinement_valid =
                    std::isfinite(output.fractional_delay_seconds);
            }
        }
    }
    output.peak_correlation = best_signed;
    if (!std::isfinite(output.delay_seconds)) {
        output.status = BinauralCueStatus::numerical_failure;
        return false;
    }
    output.status = BinauralCueStatus::valid;
    return true;
}

bool estimate_interaural_coherence(const BinauralPairedInput& input,
                                   const BinauralCueConfig& config,
                                   BinauralCoherenceResult& output) noexcept {
    output = BinauralCoherenceResult{};
    if (!valid_common(input, config)) {
        output.status = BinauralCueStatus::invalid_input;
        return false;
    }
    const double left_power = mean_square(input.left_samples, input.frame_count);
    const double right_power = mean_square(input.right_samples, input.frame_count);
    if (left_power <= config.minimum_mean_square ||
        right_power <= config.minimum_mean_square) {
        output.status = BinauralCueStatus::low_energy;
        return false;
    }
    output.zero_lag_correlation = normalized_centered_correlation(
        input.left_samples, input.right_samples, 0u, 0u, input.frame_count);
    output.status = BinauralCueStatus::valid;
    return true;
}

} // namespace dsp::psychoacoustic::research
