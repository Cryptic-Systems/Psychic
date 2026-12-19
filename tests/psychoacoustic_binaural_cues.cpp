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
    output.ild_db = 10.0 * std::log10(
        output.left_mean_square / output.right_mean_square);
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
    const std::size_t max_lag = std::min(
        std::min(config.maximum_itd_lag_samples, input.frame_count - 2u),
        static_cast<std::size_t>(std::numeric_limits<int>::max()));
    if (max_lag == 0u) {
        output.status = BinauralCueStatus::insufficient_data;
        return false;
    }

    double best_abs = -1.0;
    double best_signed = 0.0;
    int best_lag = 0;
    double second_abs = -1.0;
    for (int lag = -static_cast<int>(max_lag);
         lag <= static_cast<int>(max_lag); ++lag) {
        const std::size_t start_left = lag < 0
            ? static_cast<std::size_t>(-lag) : 0u;
        const std::size_t start_right = lag > 0
            ? static_cast<std::size_t>(lag) : 0u;
        const std::size_t count = input.frame_count -
            static_cast<std::size_t>(lag < 0 ? -lag : lag);
        if (count < 4u) continue;
        double cross = 0.0, left_energy = 0.0, right_energy = 0.0;
        for (std::size_t i = 0; i < count; ++i) {
            const double l = input.left_samples[start_left + i];
            const double r = input.right_samples[start_right + i];
            cross += l * r;
            left_energy += l * l;
            right_energy += r * r;
        }
        const double denom = std::sqrt(left_energy * right_energy);
        if (!(denom > 0.0) || !std::isfinite(denom)) continue;
        const double corr = std::max(-1.0, std::min(1.0, cross / denom));
        const double magnitude = std::fabs(corr);
        if (magnitude > best_abs) {
            if (std::abs(lag - best_lag) > 1)
                second_abs = best_abs;
            best_abs = magnitude;
            best_signed = corr;
            best_lag = lag;
        } else if (std::abs(lag - best_lag) > 1 && magnitude > second_abs) {
            second_abs = magnitude;
        }
    }
    if (best_abs < config.minimum_itd_peak_correlation) {
        output.status = BinauralCueStatus::low_energy;
        return false;
    }
    if (second_abs >= best_abs * config.itd_ambiguity_ratio) {
        output.status = BinauralCueStatus::ambiguous_peak;
        return false;
    }
    output.lag_samples = best_lag;
    output.delay_seconds = static_cast<double>(best_lag) /
                           (0.5 * input.left_sample_rate_hz +
                            0.5 * input.right_sample_rate_hz);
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
    double cross = 0.0, left_energy = 0.0, right_energy = 0.0;
    for (std::size_t i = 0; i < input.frame_count; ++i) {
        const double l = input.left_samples[i];
        const double r = input.right_samples[i];
        cross += l * r;
        left_energy += l * l;
        right_energy += r * r;
    }
    const double minimum_energy = config.minimum_mean_square *
                                  static_cast<double>(input.frame_count);
    if (left_energy <= minimum_energy || right_energy <= minimum_energy) {
        output.status = BinauralCueStatus::low_energy;
        return false;
    }
    const double denom = std::sqrt(left_energy * right_energy);
    if (!(denom > 0.0) || !std::isfinite(denom)) {
        output.status = BinauralCueStatus::numerical_failure;
        return false;
    }
    output.zero_lag_correlation = std::max(-1.0, std::min(1.0, cross / denom));
    output.status = BinauralCueStatus::valid;
    return true;
}

} // namespace dsp::psychoacoustic::research
