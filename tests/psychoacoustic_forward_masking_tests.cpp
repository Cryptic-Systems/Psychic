#include <algorithm>
#include <array>
#include "psychoacoustic_forward_masking.h"

#include <cassert>
#include <cmath>
#include <cstdio>
#include <limits>

using namespace dsp::psychoacoustic::research;

int main() {
    ForwardMaskingConfig config{};
    config.term_count = 2u;
    config.maximum_gap_seconds = 0.2;
    config.terms[0] = ForwardMaskingTerm{0.6, 0.02};
    config.terms[1] = ForwardMaskingTerm{0.3, 0.08};

    const double gaps[] = {0.0, 0.005, 0.01, 0.025, 0.05, 0.1, 0.2};
    double previous = std::numeric_limits<double>::infinity();
    for (double gap : gaps) {
        ForwardMaskingInput input{0.75, gap};
        ForwardMaskingEstimate result{};
        assert(estimate_forward_masking(input, config, result));
        assert(result.status == ForwardMaskingStatus::valid);
        assert(std::isfinite(result.excess_masking_power));
        assert(result.excess_masking_power >= 0.0);
        assert(result.excess_masking_power <= input.masker_power);
        assert(result.excess_masking_power <= previous);
        previous = result.excess_masking_power;
    }

    ForwardMaskingEstimate at_zero{};
    assert(estimate_forward_masking(ForwardMaskingInput{2.0, 0.0},
                                    config, at_zero));
    assert(std::abs(at_zero.normalized_kernel_value - 0.9) < 1.0e-12);
    assert(std::abs(at_zero.excess_masking_power - 1.8) < 1.0e-12);

    ForwardMaskingEstimate beyond{};
    assert(estimate_forward_masking(ForwardMaskingInput{1.0, 0.200001},
                                    config, beyond));
    assert(beyond.status == ForwardMaskingStatus::outside_support);
    assert(beyond.excess_masking_power == 0.0);

    ForwardMaskingEstimate invalid{};
    assert(!estimate_forward_masking(
        ForwardMaskingInput{-1.0, 0.01}, config, invalid));
    assert(invalid.status == ForwardMaskingStatus::invalid_input);
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, -0.01}, config, invalid));
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, 0.01},
        ForwardMaskingConfig{}, invalid));

    ForwardMaskingConfig invalid_weights = config;
    invalid_weights.terms[0].weight = 0.8;
    invalid_weights.terms[1].weight = 0.4;
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, 0.01}, invalid_weights, invalid));

    ForwardMaskingConfig invalid_tau = config;
    invalid_tau.terms[0].time_constant_seconds = 0.0;
    assert(!estimate_forward_masking(
        ForwardMaskingInput{1.0, 0.01}, invalid_tau, invalid));

    ForwardMaskingEstimate repeat{};
    assert(estimate_forward_masking(ForwardMaskingInput{0.75, 0.025},
                                    config, repeat));
    ForwardMaskingEstimate repeat_again{};
    assert(estimate_forward_masking(ForwardMaskingInput{0.75, 0.025},
                                    config, repeat_again));
    assert(repeat.excess_masking_power == repeat_again.excess_masking_power);

    // Duration and level are independent sweep axes. This saturating duration
    // curve is a configurable candidate, not a calibrated psychoacoustic law.
    ForwardMaskingConfig duration_config = config;
    duration_config.duration_sensitivity = 0.7;
    duration_config.duration_time_constant_seconds = 0.04;
    const double durations[] = {0.002, 0.01, 0.04, 0.1, 0.25};
    double previous_duration = -1.0;
    for (double duration : durations) {
        ForwardMaskingInput duration_input{1.0, 0.01, duration};
        ForwardMaskingEstimate duration_result{};
        assert(estimate_forward_masking(duration_input, duration_config, duration_result));
        assert(duration_result.status == ForwardMaskingStatus::valid);
        assert(duration_result.excess_masking_power >= previous_duration);
        previous_duration = duration_result.excess_masking_power;
    }
    assert(previous_duration <= 1.0);

    // Holding duration fixed, fourfold linear power produces fourfold output.
    ForwardMaskingInput level_low{0.25, 0.01, 0.04};
    ForwardMaskingInput level_high{1.0, 0.01, 0.04};
    ForwardMaskingEstimate level_low_result{}, level_high_result{};
    assert(estimate_forward_masking(level_low, duration_config, level_low_result));
    assert(estimate_forward_masking(level_high, duration_config, level_high_result));
    assert(std::abs(level_high_result.excess_masking_power -
                    4.0 * level_low_result.excess_masking_power) < 1.0e-12);

    ForwardMaskingInput invalid_duration{1.0, 0.01, -0.001};
    assert(!estimate_forward_masking(invalid_duration, duration_config, invalid));
    assert(invalid.status == ForwardMaskingStatus::invalid_input);

    // Candidate level-dependent recovery: above the reference power, stronger
    // maskers lengthen effective recovery constants. This is a hypothesis sweep.
    ForwardMaskingConfig level_config = duration_config;
    level_config.level_recovery_sensitivity = 0.25;
    level_config.level_reference_power = 1.0;
    const double masker_levels[] = {0.25, 1.0, 4.0, 16.0};
    double previous_level_kernel = -1.0;
    for (double masker_level : masker_levels) {
        ForwardMaskingInput level_input{masker_level, 0.05, 0.04};
        ForwardMaskingEstimate level_result{};
        assert(estimate_forward_masking(level_input, level_config, level_result));
        assert(level_result.status == ForwardMaskingStatus::valid);
        assert(level_result.normalized_kernel_value >= previous_level_kernel);
        previous_level_kernel = level_result.normalized_kernel_value;
    }
    assert(previous_level_kernel > 0.0);

    // At zero gap, level modulation changes no temporal recovery factor.
    ForwardMaskingEstimate level_zero_gap_low{}, level_zero_gap_high{};
    assert(estimate_forward_masking(ForwardMaskingInput{1.0, 0.0, 0.04},
                                    level_config, level_zero_gap_low));
    assert(estimate_forward_masking(ForwardMaskingInput{16.0, 0.0, 0.04},
                                    level_config, level_zero_gap_high));
    assert(std::abs(level_zero_gap_low.normalized_kernel_value -
                    level_zero_gap_high.normalized_kernel_value) < 1.0e-12);

    // Factorial duration x level x gap sweep. The current candidate is
    // explicitly separable: duration scales the temporal kernel but does not
    // alter its recovery shape. Verify this across all three axes.
    const double grid_durations[] = {0.002, 0.04, 0.2};
    const double grid_levels[] = {0.25, 1.0, 4.0, 16.0};
    const double grid_gaps[] = {0.0, 0.01, 0.05, 0.15};
    double duration_reference[4][4]{};
    for (std::size_t duration_index = 0;
         duration_index < sizeof(grid_durations) / sizeof(grid_durations[0]);
         ++duration_index) {
        const double duration = grid_durations[duration_index];
        const double duration_gain = (1.0 - level_config.duration_sensitivity) +
            level_config.duration_sensitivity *
                (1.0 - std::exp(-duration /
                    level_config.duration_time_constant_seconds));
        for (std::size_t gap_index = 0;
             gap_index < sizeof(grid_gaps) / sizeof(grid_gaps[0]); ++gap_index) {
            double previous_level_shape = -1.0;
            for (std::size_t level_index = 0;
                 level_index < sizeof(grid_levels) / sizeof(grid_levels[0]);
                 ++level_index) {
                ForwardMaskingEstimate grid_result{};
                assert(estimate_forward_masking(
                    ForwardMaskingInput{grid_levels[level_index],
                                        grid_gaps[gap_index], duration},
                    level_config, grid_result));
                assert(grid_result.status == ForwardMaskingStatus::valid);
                const double recovered_shape =
                    grid_result.normalized_kernel_value / duration_gain;
                assert(std::isfinite(recovered_shape));
                assert(recovered_shape >= previous_level_shape - 1.0e-12);
                previous_level_shape = recovered_shape;
                if (duration_index == 0u) {
                    duration_reference[level_index][gap_index] = recovered_shape;
                } else {
                    assert(std::abs(recovered_shape -
                        duration_reference[level_index][gap_index]) < 1.0e-12);
                }
            }
        }
    }

    // Contrast level-response families analytically; this tests identifiability,
    // not which law listeners follow.
    const double comparison_powers[] = {1.0, 4.0, 16.0};
    const double comparison_gaps[] = {0.0, 0.01, 0.05, 0.15};
    for (double gap : comparison_gaps) {
        double baseline_kernel = 0.0;
        for (std::size_t i = 0; i < config.term_count; ++i) {
            baseline_kernel += config.terms[i].weight *
                std::exp(-gap / config.terms[i].time_constant_seconds);
        }
        for (double power : comparison_powers) {
            // Amplitude-only compression changes magnitude, not normalized shape.
            const double gamma = 0.85;
            const double amplitude_output = power * std::pow(power, gamma - 1.0) * baseline_kernel;
            const double amplitude_normalized = amplitude_output /
                (power * std::pow(power, gamma - 1.0));
            assert(std::abs(amplitude_normalized - baseline_kernel) < 1.0e-12);

            // Recovery-time modulation changes normalized shape with level,
            // except at zero gap where every exponential equals one.
            ForwardMaskingEstimate recovery{};
            assert(estimate_forward_masking(ForwardMaskingInput{power, gap, 0.04},
                                            level_config, recovery));
            assert(recovery.status == ForwardMaskingStatus::valid);
            if (gap == 0.0) {
                const double duration_gain = (1.0 - level_config.duration_sensitivity) +
                    level_config.duration_sensitivity *
                    (1.0 - std::exp(-0.04 / level_config.duration_time_constant_seconds));
                assert(std::abs(recovery.normalized_kernel_value -
                    duration_gain * (config.terms[0].weight + config.terms[1].weight)) < 1.0e-12);
            }
        }
    }

    // Third level-response family: reweight fixed fast/slow components.
    // The total weight stays constant, so zero-gap gain is level-invariant;
    // away from zero, shifting weight toward the slow component changes shape.
    const double mixture_fast_tau = 0.012;
    const double mixture_slow_tau = 0.090;
    const double mixture_total_weight = 0.8;
    const double mixture_slow_weight_low = 0.20;
    const double mixture_slow_weight_high = 0.60;
    const double mixture_reference_power = 1.0;
    const double mixture_level_span_octaves = 4.0;
    auto mixture_slow_weight = [&](double power) {
        const double level_octaves = std::log2(power / mixture_reference_power);
        const double coordinate = std::max(0.0, std::min(1.0,
            level_octaves / mixture_level_span_octaves));
        return mixture_slow_weight_low + coordinate *
            (mixture_slow_weight_high - mixture_slow_weight_low);
    };
    auto mixture_kernel = [&](double power, double gap) {
        const double slow_weight = mixture_slow_weight(power);
        const double fast_weight = mixture_total_weight - slow_weight;
        return fast_weight * std::exp(-gap / mixture_fast_tau) +
            slow_weight * std::exp(-gap / mixture_slow_tau);
    };
    const double mixture_levels[] = {1.0, 2.0, 4.0, 8.0, 16.0};
    const double mixture_gaps[] = {0.0, 0.01, 0.05, 0.15};
    for (double gap : mixture_gaps) {
        double previous_mixture_shape = -1.0;
        for (double power : mixture_levels) {
            const double shape = mixture_kernel(power, gap);
            assert(std::isfinite(shape));
            assert(shape >= 0.0 && shape <= mixture_total_weight);
            if (gap == 0.0) {
                assert(std::abs(shape - mixture_total_weight) < 1.0e-12);
            } else {
                assert(shape >= previous_mixture_shape - 1.0e-12);
            }
            previous_mixture_shape = shape;
        }
    }
    // Fixed taus + changing weights is a different parameter operation from
    // changing taus with fixed weights. These are structural comparisons only.
    const double low_level_mixture = mixture_kernel(1.0, 0.05);
    const double high_level_mixture = mixture_kernel(16.0, 0.05);
    assert(high_level_mixture > low_level_mixture);
    ForwardMaskingEstimate low_level_recovery{}, high_level_recovery{};
    assert(estimate_forward_masking(ForwardMaskingInput{1.0, 0.05, 0.04},
                                    level_config, low_level_recovery));
    assert(estimate_forward_masking(ForwardMaskingInput{16.0, 0.05, 0.04},
                                    level_config, high_level_recovery));
    assert(high_level_recovery.normalized_kernel_value >
           low_level_recovery.normalized_kernel_value);

    // Compare normalized multi-delay signatures, not only a single delay.
    // This checks whether the three equations are distinguishable on this
    // deliberately small synthetic grid; it does not identify auditory truth.
    const double signature_gaps[] = {0.01, 0.05, 0.15};
    auto recovery_signature = [&](double power, double zero_gap_gain) {
        double signature[3]{};
        for (std::size_t i = 0; i < 3u; ++i) {
            ForwardMaskingEstimate estimate{};
            assert(estimate_forward_masking(
                ForwardMaskingInput{power, signature_gaps[i], 0.04},
                level_config, estimate));
            assert(estimate.status == ForwardMaskingStatus::valid);
            signature[i] = estimate.normalized_kernel_value / zero_gap_gain;
        }
        return std::array<double, 3>{signature[0], signature[1], signature[2]};
    };
    auto mixture_signature = [&](double power) {
        return std::array<double, 3>{
            mixture_kernel(power, signature_gaps[0]) / mixture_total_weight,
            mixture_kernel(power, signature_gaps[1]) / mixture_total_weight,
            mixture_kernel(power, signature_gaps[2]) / mixture_total_weight};
    };
    const double duration_gain_for_signature =
        (1.0 - level_config.duration_sensitivity) +
        level_config.duration_sensitivity *
            (1.0 - std::exp(-0.04 / level_config.duration_time_constant_seconds));
    const auto recovery_low_signature = recovery_signature(1.0, duration_gain_for_signature * 0.9);
    const auto recovery_high_signature = recovery_signature(16.0, duration_gain_for_signature * 0.9);
    const auto mixture_low_signature = mixture_signature(1.0);
    const auto mixture_high_signature = mixture_signature(16.0);
    auto signature_distance = [](const std::array<double, 3>& a,
                                 const std::array<double, 3>& b) {
        double squared = 0.0;
        for (std::size_t i = 0; i < 3u; ++i) {
            const double difference = a[i] - b[i];
            squared += difference * difference;
        }
        return std::sqrt(squared);
    };
    assert(signature_distance(recovery_low_signature, recovery_high_signature) > 0.05);
    assert(signature_distance(mixture_low_signature, mixture_high_signature) > 0.05);
    assert(signature_distance(recovery_high_signature, mixture_high_signature) > 0.05);

    // Amplitude-only compression is level-dependent in magnitude but its
    // normalized delay signature is exactly invariant across these powers.
    std::array<double, 3> amplitude_signature_low{};
    std::array<double, 3> amplitude_signature_high{};
    for (std::size_t i = 0; i < 3u; ++i) {
        double kernel = 0.0;
        for (std::size_t term = 0; term < config.term_count; ++term) {
            kernel += config.terms[term].weight *
                std::exp(-signature_gaps[i] / config.terms[term].time_constant_seconds);
        }
        const double low_magnitude = 1.0 * std::pow(1.0, 0.85 - 1.0);
        const double high_magnitude = 16.0 * std::pow(16.0, 0.85 - 1.0);
        amplitude_signature_low[i] = low_magnitude * kernel / low_magnitude;
        amplitude_signature_high[i] = high_magnitude * kernel / high_magnitude;
    }
    assert(signature_distance(amplitude_signature_low,
                              amplitude_signature_high) < 1.0e-12);
    assert(signature_distance(amplitude_signature_high,
                              recovery_high_signature) > 0.05);
    assert(signature_distance(amplitude_signature_high,
                              mixture_high_signature) > 0.05);

    // A compact late-tail/early-response ratio is another shape diagnostic.
    // It is not a perceptual metric; it summarizes recovery curvature over
    // the selected delay window and should be interpreted only with that window.
    const double recovery_tail_ratio_low =
        recovery_low_signature[2] / recovery_low_signature[0];
    const double recovery_tail_ratio_high =
        recovery_high_signature[2] / recovery_high_signature[0];
    const double mixture_tail_ratio_low =
        mixture_low_signature[2] / mixture_low_signature[0];
    const double mixture_tail_ratio_high =
        mixture_high_signature[2] / mixture_high_signature[0];
    const double amplitude_tail_ratio_low =
        amplitude_signature_low[2] / amplitude_signature_low[0];
    const double amplitude_tail_ratio_high =
        amplitude_signature_high[2] / amplitude_signature_high[0];
    assert(recovery_tail_ratio_high > recovery_tail_ratio_low);
    assert(mixture_tail_ratio_high > mixture_tail_ratio_low);
    assert(std::abs(amplitude_tail_ratio_high -
                    amplitude_tail_ratio_low) < 1.0e-12);
    // The chosen illustrative settings produce distinct high-level tail
    // ratios; this is a numerical contrast, not a claim of universal separation.
    assert(std::abs(recovery_tail_ratio_high -
                    mixture_tail_ratio_high) > 0.02);

    // Identifiability boundary: when level sensitivity is disabled, the
    // recovery-time family collapses to the same normalized signature as
    // amplitude-only compression. This is exact structural ambiguity.
    ForwardMaskingConfig no_level_recovery = level_config;
    no_level_recovery.level_recovery_sensitivity = 0.0;
    std::array<double, 3> no_recovery_level_signature{};
    for (std::size_t i = 0; i < 3u; ++i) {
        ForwardMaskingEstimate estimate{};
        assert(estimate_forward_masking(
            ForwardMaskingInput{16.0, signature_gaps[i], 0.04},
            no_level_recovery, estimate));
        assert(estimate.status == ForwardMaskingStatus::valid);
        no_recovery_level_signature[i] =
            estimate.normalized_kernel_value / duration_gain_for_signature;
    }
    assert(signature_distance(no_recovery_level_signature,
                              amplitude_signature_high) < 1.0e-12);

    // The mixture family has the same ambiguity when its slow-component
    // weight does not change with level: its normalized signature is fixed.
    const double constant_mixture_slow_weight = 0.40;
    const double constant_mixture_fast_weight =
        mixture_total_weight - constant_mixture_slow_weight;
    std::array<double, 3> constant_mixture_low{}, constant_mixture_high{};
    for (std::size_t i = 0; i < 3u; ++i) {
        const double kernel =
            constant_mixture_fast_weight *
                std::exp(-signature_gaps[i] / mixture_fast_tau) +
            constant_mixture_slow_weight *
                std::exp(-signature_gaps[i] / mixture_slow_tau);
        constant_mixture_low[i] = kernel / mixture_total_weight;
        constant_mixture_high[i] = kernel / mixture_total_weight;
    }
    assert(signature_distance(constant_mixture_low,
                              constant_mixture_high) < 1.0e-12);

    // Weak level sensitivity can fall below a declared numerical comparison
    // tolerance. This tolerance is a software diagnostic, not a listener/noise
    // threshold; real distinguishability needs measured uncertainty.
    ForwardMaskingConfig weak_level_recovery = level_config;
    weak_level_recovery.level_recovery_sensitivity = 0.001;
    std::array<double, 3> weak_recovery_signature{};
    for (std::size_t i = 0; i < 3u; ++i) {
        ForwardMaskingEstimate estimate{};
        assert(estimate_forward_masking(
            ForwardMaskingInput{16.0, signature_gaps[i], 0.04},
            weak_level_recovery, estimate));
        assert(estimate.status == ForwardMaskingStatus::valid);
        weak_recovery_signature[i] =
            estimate.normalized_kernel_value / duration_gain_for_signature;
    }
    assert(signature_distance(weak_recovery_signature,
                              amplitude_signature_high) < 0.01);

    ForwardMaskingConfig invalid_level_config = level_config;
    invalid_level_config.level_reference_power = 0.0;
    assert(!estimate_forward_masking(ForwardMaskingInput{1.0, 0.01, 0.04},
                                     invalid_level_config, invalid));
    assert(invalid.status == ForwardMaskingStatus::invalid_input);


    // Finite-window parameter fitting: allow a two-component mixture model to
    // optimize its own fast/slow time constants and level-dependent weights
    // against synthetic recovery-time data. Fit only the training grid; delay
    // and level holdouts are evaluated afterward.
    const double fit_training_levels[] = {1.0, 4.0, 16.0};
    const double fit_training_gaps[] = {0.005, 0.02, 0.06, 0.12};
    const double fit_holdout_levels[] = {2.0, 8.0};
    const double fit_holdout_gaps[] = {0.035, 0.09};
    auto recovery_target = [](double power, double gap) {
        const double scale = 1.0 + 0.25 * std::max(0.0, std::log(power));
        return 0.6 * std::exp(-gap / (0.02 * scale)) +
               0.3 * std::exp(-gap / (0.08 * scale));
    };
    auto fitted_mixture = [](double power, double gap,
                             double fast_tau, double slow_tau,
                             double slow_weight_at_reference,
                             double slow_weight_at_high_level) {
        const double level_coordinate = std::max(0.0, std::min(1.0,
            std::log2(power) / 4.0));
        const double slow_weight = slow_weight_at_reference +
            level_coordinate * (slow_weight_at_high_level -
                                slow_weight_at_reference);
        const double fast_weight = 0.9 - slow_weight;
        return fast_weight * std::exp(-gap / fast_tau) +
               slow_weight * std::exp(-gap / slow_tau);
    };

    double best_fit_error = std::numeric_limits<double>::infinity();
    double best_fast_tau = 0.0;
    double best_slow_tau = 0.0;
    double best_slow_weight_low = 0.0;
    double best_slow_weight_high = 0.0;
    for (std::size_t fast_index = 0; fast_index < 22u; ++fast_index) {
        const double fast_tau = 0.008 + 0.002 * fast_index;
        for (std::size_t slow_index = 0; slow_index < 31u; ++slow_index) {
            const double slow_tau = 0.05 + 0.005 * slow_index;
            if (slow_tau <= fast_tau) {
                continue;
            }
            for (std::size_t low_weight_index = 0;
                 low_weight_index < 11u; ++low_weight_index) {
                const double low_weight = 0.1 + 0.05 * low_weight_index;
                for (std::size_t high_weight_index = 0;
                     high_weight_index < 15u; ++high_weight_index) {
                    const double high_weight = 0.1 + 0.05 * high_weight_index;
                    if (high_weight < low_weight) {
                        continue;
                    }
                    double squared_error = 0.0;
                    std::size_t observations = 0u;
                    for (double power : fit_training_levels) {
                        for (double gap : fit_training_gaps) {
                            const double prediction = fitted_mixture(
                                power, gap, fast_tau, slow_tau,
                                low_weight, high_weight);
                            const double difference =
                                prediction - recovery_target(power, gap);
                            squared_error += difference * difference;
                            ++observations;
                        }
                    }
                    const double mean_squared_error =
                        squared_error / static_cast<double>(observations);
                    if (mean_squared_error < best_fit_error) {
                        best_fit_error = mean_squared_error;
                        best_fast_tau = fast_tau;
                        best_slow_tau = slow_tau;
                        best_slow_weight_low = low_weight;
                        best_slow_weight_high = high_weight;
                    }
                }
            }
        }
    }
    assert(std::isfinite(best_fit_error));
    assert(best_slow_tau > best_fast_tau);
    assert(best_slow_weight_high >= best_slow_weight_low);
    assert(std::sqrt(best_fit_error) < 0.01);

    double holdout_squared_error = 0.0;
    double holdout_maximum_error = 0.0;
    std::size_t holdout_observations = 0u;
    for (double power : fit_holdout_levels) {
        for (double gap : fit_holdout_gaps) {
            const double prediction = fitted_mixture(
                power, gap, best_fast_tau, best_slow_tau,
                best_slow_weight_low, best_slow_weight_high);
            const double difference =
                prediction - recovery_target(power, gap);
            holdout_squared_error += difference * difference;
            holdout_maximum_error = std::max(
                holdout_maximum_error, std::abs(difference));
            ++holdout_observations;
        }
    }
    const double holdout_rmse = std::sqrt(
        holdout_squared_error / static_cast<double>(holdout_observations));
    assert(holdout_rmse < 0.01);
    assert(holdout_maximum_error < 0.01);
    std::printf("Mixture fit to recovery-time synthetic target: "
                "train RMSE=%.6f, held-out RMSE=%.6f, max held-out=%.6f\\n",
                std::sqrt(best_fit_error), holdout_rmse,
                holdout_maximum_error);
    
    // Reverse the experiment: generate level-dependent mixture-reweighting
    // data, then fit a recovery-time family with shared level-dependent time
    // scaling. Evaluate on held-out levels and delays.
    auto mixture_reweighting_target = [](double power, double gap) {
        const double level_coordinate = std::max(0.0, std::min(1.0,
            std::log2(power) / 4.0));
        const double slow_weight = 0.3 + 0.3 * level_coordinate;
        return (0.9 - slow_weight) * std::exp(-gap / 0.02) +
               slow_weight * std::exp(-gap / 0.08);
    };
    auto fitted_recovery_time = [](double power, double gap,
                                   double fast_tau, double slow_tau,
                                   double fast_weight,
                                   double level_sensitivity) {
        const double scale = 1.0 + level_sensitivity *
            std::max(0.0, std::log(power));
        return fast_weight * std::exp(-gap / (fast_tau * scale)) +
               (0.9 - fast_weight) *
                   std::exp(-gap / (slow_tau * scale));
    };

    double reverse_best_error = std::numeric_limits<double>::infinity();
    double reverse_fast_tau = 0.0;
    double reverse_slow_tau = 0.0;
    double reverse_fast_weight = 0.0;
    double reverse_level_sensitivity = 0.0;
    for (std::size_t fast_index = 0; fast_index < 22u; ++fast_index) {
        const double fast_tau = 0.008 + 0.002 * fast_index;
        for (std::size_t slow_index = 0; slow_index < 31u; ++slow_index) {
            const double slow_tau = 0.05 + 0.005 * slow_index;
            if (slow_tau <= fast_tau) continue;
            for (std::size_t weight_index = 0;
                 weight_index < 15u; ++weight_index) {
                const double fast_weight = 0.1 + 0.05 * weight_index;
                for (std::size_t sensitivity_index = 0;
                     sensitivity_index < 25u; ++sensitivity_index) {
                    const double sensitivity =
                        0.025 * sensitivity_index;
                    double squared_error = 0.0;
                    std::size_t observations = 0u;
                    for (double power : fit_training_levels) {
                        for (double gap : fit_training_gaps) {
                            const double difference = fitted_recovery_time(
                                power, gap, fast_tau, slow_tau,
                                fast_weight, sensitivity) -
                                mixture_reweighting_target(power, gap);
                            squared_error += difference * difference;
                            ++observations;
                        }
                    }
                    const double mean_squared_error =
                        squared_error / static_cast<double>(observations);
                    if (mean_squared_error < reverse_best_error) {
                        reverse_best_error = mean_squared_error;
                        reverse_fast_tau = fast_tau;
                        reverse_slow_tau = slow_tau;
                        reverse_fast_weight = fast_weight;
                        reverse_level_sensitivity = sensitivity;
                    }
                }
            }
        }
    }
    assert(std::isfinite(reverse_best_error));
    assert(reverse_slow_tau > reverse_fast_tau);
    assert(std::sqrt(reverse_best_error) < 0.01);

    double reverse_holdout_squared_error = 0.0;
    double reverse_holdout_maximum_error = 0.0;
    std::size_t reverse_holdout_observations = 0u;
    for (double power : fit_holdout_levels) {
        for (double gap : fit_holdout_gaps) {
            const double difference = fitted_recovery_time(
                power, gap, reverse_fast_tau, reverse_slow_tau,
                reverse_fast_weight, reverse_level_sensitivity) -
                mixture_reweighting_target(power, gap);
            reverse_holdout_squared_error += difference * difference;
            reverse_holdout_maximum_error = std::max(
                reverse_holdout_maximum_error, std::abs(difference));
            ++reverse_holdout_observations;
        }
    }
    const double reverse_holdout_rmse = std::sqrt(
        reverse_holdout_squared_error /
        static_cast<double>(reverse_holdout_observations));
    assert(reverse_holdout_rmse < 0.01);
    assert(reverse_holdout_maximum_error < 0.01);
    std::printf("Recovery-time fit to mixture-reweighting synthetic target: "
                "train RMSE=%.6f, held-out RMSE=%.6f, max held-out=%.6f\\n",
                std::sqrt(reverse_best_error), reverse_holdout_rmse,
                reverse_holdout_maximum_error);


    std::puts("Forward masking kernel tests passed.");
    return 0;
}
