#include "psychoacoustic_binaural_ec.h"

#include <cmath>
#include <cstddef>
#include <limits>

namespace dsp::psychoacoustic::research {
namespace {

struct Fit {
    bool valid = false;
    BinauralEcReference reference = BinauralEcReference::left;
    int lag = 0;
    double gain = 1.0;
    double residual = 0.0;
    std::size_t overlap = 0u;
    bool delay_search_saturated = false;
    bool gain_saturated = false;
};

double polarity_sign(BinauralChannelPolarity polarity) noexcept {
    return polarity == BinauralChannelPolarity::inverted ? -1.0 : 1.0;
}

double canonical_sample(const float* samples, BinauralChannelPolarity polarity,
                        std::size_t index) noexcept {
    return polarity_sign(polarity) * static_cast<double>(samples[index]);
}

bool finite_positive(double x) noexcept {
    return std::isfinite(x) && x > 0.0;
}

void overlap_for_lag(
    std::size_t count, int lag, std::size_t& begin,
    std::size_t& end) noexcept {
    begin = lag < 0 ? static_cast<std::size_t>(-lag) : 0u;
    end = lag > 0 ? count - static_cast<std::size_t>(lag) : count;
}

Fit fit_masker(
    const BinauralPairedInput& masker,
    std::size_t maximum_delay,
    double minimum_gain,
    double maximum_gain) noexcept {
    Fit best{};
    const std::size_t count = masker.frame_count;
    const int max_lag = static_cast<int>(
        maximum_delay < count ? maximum_delay : count - 1u);

    // Fixed, bounded search. Left-reference candidates are visited first;
    // strict improvement preserves deterministic tie ordering.
    for (unsigned orientation = 0u; orientation < 2u; ++orientation) {
        const bool left_reference = orientation == 0u;
        const float* reference = left_reference
            ? masker.left_samples : masker.right_samples;
        const float* other = left_reference
            ? masker.right_samples : masker.left_samples;
        const BinauralChannelPolarity reference_polarity = left_reference
            ? masker.left_polarity : masker.right_polarity;
        const BinauralChannelPolarity other_polarity = left_reference
            ? masker.right_polarity : masker.left_polarity;
        for (int lag = -max_lag; lag <= max_lag; ++lag) {
            std::size_t begin = 0u, end = 0u;
            overlap_for_lag(count, lag, begin, end);
            double reference_mean = 0.0;
            double other_mean = 0.0;
            for (std::size_t i = begin; i < end; ++i) {
                reference_mean += canonical_sample(reference, reference_polarity, i);
                other_mean += canonical_sample(other, other_polarity, static_cast<std::size_t>(static_cast<long long>(i) + lag));
            }
            const double overlap = static_cast<double>(end - begin);
            reference_mean /= overlap;
            other_mean /= overlap;
            double cross = 0.0;
            double other_energy = 0.0;
            for (std::size_t i = begin; i < end; ++i) {
                const double a = canonical_sample(reference, reference_polarity, i) - reference_mean;
                const double b = canonical_sample(other, other_polarity, static_cast<std::size_t>(static_cast<long long>(i) + lag)) -
                    other_mean;
                cross += a * b;
                other_energy += b * b;
            }
            if (!finite_positive(other_energy) || !std::isfinite(cross)) {
                continue;
            }
            double gain = cross / other_energy;
            if (!std::isfinite(gain)) continue;
            const bool gain_saturated =
                gain < minimum_gain || gain > maximum_gain;
            if (gain < minimum_gain) gain = minimum_gain;
            if (gain > maximum_gain) gain = maximum_gain;

            double residual = 0.0;
            for (std::size_t i = begin; i < end; ++i) {
                const double a = canonical_sample(reference, reference_polarity, i) - reference_mean;
                const double b = canonical_sample(other, other_polarity, static_cast<std::size_t>(static_cast<long long>(i) + lag)) -
                    other_mean;
                const double error = a - gain * b;
                residual += error * error;
            }
            residual /= static_cast<double>(end - begin);
            // Fit centered waveforms so constant channel offsets do not bias
            // the equalization gain or delay; report AC residual energy only.
            // Normalize by the combined channel weights. Without this term,
            // swapping ears changes the residual scale when the fitted gain
            // becomes its reciprocal, biasing orientation selection.
            residual /= (1.0 + gain * gain);
            if (!std::isfinite(residual) || residual < 0.0) continue;
            if (!best.valid || residual < best.residual) {
                best.valid = true;
                best.reference = left_reference
                    ? BinauralEcReference::left
                    : BinauralEcReference::right;
                best.lag = lag;
                best.gain = gain;
                best.residual = residual;
                best.overlap = end - begin;
                best.delay_search_saturated = maximum_delay > 0u &&
                    (lag == -max_lag || lag == max_lag);
                best.gain_saturated = gain_saturated;
            }
        }
    }
    return best;
}

double transformed_mean_square(
    const BinauralPairedInput& pair,
    const Fit& fit) noexcept {
    const bool left_reference = fit.reference == BinauralEcReference::left;
    const float* reference = left_reference
        ? pair.left_samples : pair.right_samples;
    const float* other = left_reference
        ? pair.right_samples : pair.left_samples;
    const BinauralChannelPolarity reference_polarity = left_reference
        ? pair.left_polarity : pair.right_polarity;
    const BinauralChannelPolarity other_polarity = left_reference
        ? pair.right_polarity : pair.left_polarity;
    std::size_t begin = 0u, end = 0u;
    overlap_for_lag(pair.frame_count, fit.lag, begin, end);
    double reference_mean = 0.0;
    double other_mean = 0.0;
    for (std::size_t i = begin; i < end; ++i) {
        reference_mean += canonical_sample(reference, reference_polarity, i);
        other_mean += canonical_sample(other, other_polarity, static_cast<std::size_t>(static_cast<long long>(i) + fit.lag));
    }
    const double overlap = static_cast<double>(end - begin);
    reference_mean /= overlap;
    other_mean /= overlap;
    double energy = 0.0;
    for (std::size_t i = begin; i < end; ++i) {
        const double a = canonical_sample(reference, reference_polarity, i) - reference_mean;
        const double b = canonical_sample(other, other_polarity, static_cast<std::size_t>(static_cast<long long>(i) + fit.lag)) -
            other_mean;
        const double value = a - fit.gain * b;
        energy += value * value;
    }
    // Use the same symmetric normalization as the masker fit so residual
    // energies remain invariant when reference and other channels are swapped.
    return (energy / static_cast<double>(end - begin)) /
        (1.0 + fit.gain * fit.gain);
}

} // namespace

bool estimate_binaural_ec(
    const BinauralMaskingInput& input,
    const BinauralEcConfig& config,
    BinauralEcResult& output) noexcept {
    output = BinauralEcResult{};
    if (config.maximum_delay_samples > 128u ||
        !finite_positive(config.minimum_gain) ||
        !finite_positive(config.maximum_gain) ||
        config.maximum_gain < config.minimum_gain ||
        !finite_positive(config.internal_noise_mean_square) ||
        !finite_positive(config.maximum_absolute_release_db)) {
        output.status = BinauralEcStatus::invalid_input;
        return false;
    }

    BinauralBetterEarResult better{};
    if (!estimate_binaural_better_ear(
            input, config.better_ear, better)) {
        output.status = better.status ==
            BinauralBetterEarStatus::alignment_uncertain
            ? BinauralEcStatus::alignment_uncertain
            : (better.status == BinauralBetterEarStatus::low_target_energy
                ? BinauralEcStatus::low_target_energy
                : (better.status == BinauralBetterEarStatus::low_masker_energy
                    ? BinauralEcStatus::low_masker_energy
                    : BinauralEcStatus::invalid_input));
        return false;
    }

    const Fit fit = fit_masker(
        input.masker, config.maximum_delay_samples,
        config.minimum_gain, config.maximum_gain);
    if (!fit.valid || fit.overlap < 2u) {
        output.status = BinauralEcStatus::numerical_failure;
        return false;
    }

    const double target_residual = transformed_mean_square(input.target, fit);
    const double masker_residual = transformed_mean_square(input.masker, fit);
    if (!std::isfinite(target_residual) ||
        !std::isfinite(masker_residual) ||
        target_residual < 0.0 || masker_residual < 0.0) {
        output.status = BinauralEcStatus::numerical_failure;
        return false;
    }
    // The input samples are float. A mathematically cancelled target can
    // therefore leave a small residual from float quantization even though
    // the EC arithmetic itself uses double. Treat residuals at that precision
    // floor as unobservable rather than reporting spurious target survival.
    double target_input_scale = better.left_target_mean_square;
    if (better.right_target_mean_square > target_input_scale) {
        target_input_scale = better.right_target_mean_square;
    }
    const double float_epsilon =
        static_cast<double>(std::numeric_limits<float>::epsilon());
    const double target_precision_floor =
        4.0 * float_epsilon * float_epsilon * target_input_scale;
    const double target_energy_floor =
        target_precision_floor > config.better_ear.minimum_mean_square
            ? target_precision_floor
            : config.better_ear.minimum_mean_square;
    if (target_residual <= target_energy_floor) {
        output.status = BinauralEcStatus::low_target_energy;
        return false;
    }

    const double effective_masker =
        masker_residual + config.internal_noise_mean_square;
    if (!finite_positive(effective_masker)) {
        output.status = BinauralEcStatus::numerical_failure;
        return false;
    }
    constexpr double kTenOverLnTen = 4.3429448190325182765;
    const double candidate_snr = kTenOverLnTen *
        (std::log(target_residual) - std::log(effective_masker));
    if (!std::isfinite(candidate_snr)) {
        output.status = BinauralEcStatus::numerical_failure;
        return false;
    }

    const double raw_release = candidate_snr - better.better_ear_snr_db;
    if (!std::isfinite(raw_release)) {
        output.status = BinauralEcStatus::numerical_failure;
        return false;
    }
    const double limit = config.maximum_absolute_release_db;
    output.release_saturated = raw_release > limit || raw_release < -limit;
    output.delay_search_saturated = fit.delay_search_saturated;
    output.gain_saturated = fit.gain_saturated;
    output.release_db = raw_release > limit ? limit
        : (raw_release < -limit ? -limit : raw_release);
    output.reference = fit.reference;
    output.equalization_delay_samples =
        fit.reference == BinauralEcReference::left ? fit.lag : -fit.lag;
    output.equalization_gain = fit.gain;
    output.masker_residual_mean_square = masker_residual;
    output.target_residual_mean_square = target_residual;
    output.effective_masker_mean_square = effective_masker;
    output.candidate_snr_db = candidate_snr;
    output.better_ear_snr_db = better.better_ear_snr_db;
    output.status = BinauralEcStatus::valid;
    return true;
}

} // namespace dsp::psychoacoustic::research
