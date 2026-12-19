#include "psychoacoustic_binaural_ec.h"

#include <cassert>
#include <cmath>
#include <cstddef>
#include <limits>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr std::size_t kN = 256u;
void fill(float* p, float value) {
    for (std::size_t i = 0; i < kN; ++i) p[i] = value;
}
BinauralMaskingInput make_input(
    const float* tl, const float* tr,
    const float* ml, const float* mr) {
    BinauralMaskingInput x{};
    x.target.left_samples = tl; x.target.right_samples = tr;
    x.target.frame_count = kN;
    x.target.left_sample_rate_hz = x.target.right_sample_rate_hz = 48000.0;
    x.masker.left_samples = ml; x.masker.right_samples = mr;
    x.masker.frame_count = kN;
    x.masker.left_sample_rate_hz = x.masker.right_sample_rate_hz = 48000.0;
    return x;
}
double canonical_gain(const BinauralEcResult& result) {
    return result.reference == BinauralEcReference::left
        ? result.equalization_gain : 1.0 / result.equalization_gain;
}
}

int main() {
    float tl[kN]{}, tr[kN]{}, ml[kN]{}, mr[kN]{};
    BinauralEcConfig cfg{};
    BinauralEcResult out{};

    // Diotic target and masker cancel together: use a non-DC waveform so
    // the AC-centering stage does not classify the fixture itself as silence.
    for (std::size_t i = 0; i < kN; ++i) {
        const float sample = 0.2f * static_cast<float>(
            std::sin(0.17 * static_cast<double>(i)) +
            0.31 * std::sin(0.071 * static_cast<double>(i)));
        tl[i] = tr[i] = ml[i] = mr[i] = sample;
    }
    auto input = make_input(tl, tr, ml, mr);
    assert(!estimate_binaural_ec(input, cfg, out));
    assert(out.status == BinauralEcStatus::low_target_energy);

    // Antiphasic target with a diotic masker: the masker-derived transform
    // cancels masker while retaining target. This is a synthetic control only.
    double target_mean = 0.0;
    for (std::size_t i = 0; i < kN; ++i) {
        const float sample = 0.2f * static_cast<float>(
            std::sin(0.17 * static_cast<double>(i)) +
            0.31 * std::sin(0.071 * static_cast<double>(i)));
        tl[i] = ml[i] = mr[i] = sample;
        tr[i] = -sample;
        target_mean += sample;
    }
    target_mean /= static_cast<double>(kN);
    double target_variance = 0.0;
    for (std::size_t i = 0; i < kN; ++i) {
        const double centered = static_cast<double>(tl[i]) - target_mean;
        target_variance += centered * centered;
    }
    target_variance /= static_cast<double>(kN);
    assert(estimate_binaural_ec(input, cfg, out));
    assert(out.status == BinauralEcStatus::valid);
    assert(out.masker_residual_mean_square < 1.0e-10);
    // Antiphasic target residual is twice its centered per-channel variance
    // under the symmetric two-channel normalization.
    assert(std::fabs(out.target_residual_mean_square -
                     2.0 * target_variance) < 1.0e-6);
    assert(out.release_db > 0.0);
    assert(std::fabs(out.equalization_gain - 1.0) < 1.0e-6);
    assert(out.release_saturated);

    // Scaling signal and masker by 0.5 while scaling the explicit internal
    // noise power by 0.25 preserves this model's dimensionless SNR descriptor.
    const double original_release = out.release_db;
    for (std::size_t i = 0; i < kN; ++i) {
        tl[i] *= 0.5f; tr[i] *= 0.5f;
        ml[i] *= 0.5f; mr[i] *= 0.5f;
    }
    cfg.internal_noise_mean_square *= 0.25;
    assert(estimate_binaural_ec(input, cfg, out));
    assert(std::fabs(out.release_db - original_release) < 1.0e-5);

    // Controlled delay/gain matrix. Each trial uses deterministic,
    // broadband-like synthetic samples and a target transformed by the same
    // known channel relation. Both delay signs and channel swaps are covered.
    {
        float base_masker[kN]{}, base_target[kN]{};
        unsigned state = 0x51a7u;
        for (std::size_t i = 0; i < kN; ++i) {
            state = state * 1664525u + 1013904223u;
            base_masker[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            state = state * 1664525u + 1013904223u;
            base_target[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
        }
        const int delays[] = {-6, -3, 0, 3, 6};
        const double gains[] = {0.5, 1.0, 1.8};
        for (int delay : delays) {
            for (double gain : gains) {
                fill(ml, 0.0f); fill(mr, 0.0f);
                fill(tl, 0.0f); fill(tr, 0.0f);
                for (std::size_t i = 0; i < kN; ++i) {
                    const long long source =
                        static_cast<long long>(i) - delay;
                    if (source >= 0 &&
                        source < static_cast<long long>(kN)) {
                        mr[i] = static_cast<float>(
                            base_masker[static_cast<std::size_t>(source)] /
                            gain);
                        tr[i] = static_cast<float>(
                            -base_target[static_cast<std::size_t>(source)] /
                            gain);
                    }
                    ml[i] = base_masker[i];
                    tl[i] = base_target[i];
                }
                cfg.internal_noise_mean_square = 1.0e-12;
                input = make_input(tl, tr, ml, mr);
                assert(estimate_binaural_ec(input, cfg, out));
                assert(out.status == BinauralEcStatus::valid);
                // The EC result must carry the independently computed
                // better-ear baseline, not a separately approximated value.
                BinauralBetterEarResult better{};
                assert(estimate_binaural_better_ear(
                    input, cfg.better_ear, better));
                assert(better.status == BinauralBetterEarStatus::valid);
                assert(std::fabs(out.better_ear_snr_db -
                                 better.better_ear_snr_db) < 1.0e-9);
                const double raw_release =
                    out.candidate_snr_db - better.better_ear_snr_db;
                const double expected_release =
                    raw_release > cfg.maximum_absolute_release_db
                    ? cfg.maximum_absolute_release_db
                    : (raw_release < -cfg.maximum_absolute_release_db
                        ? -cfg.maximum_absolute_release_db : raw_release);
                const bool expected_release_saturated =
                    raw_release > cfg.maximum_absolute_release_db ||
                    raw_release < -cfg.maximum_absolute_release_db;
                assert(std::fabs(out.release_db - expected_release) < 1.0e-9);
                assert(out.release_saturated == expected_release_saturated);
                assert(out.masker_residual_mean_square < 1.0e-8);
                assert(out.target_residual_mean_square > 0.1);
                // Recover the known physical interaural delay. Gain is
                // expressed relative to the selected reference ear, so its
                // expected value is reciprocal when the right ear is reference.
                assert(out.equalization_delay_samples == delay);
                const double expected_fit_gain =
                    out.reference == BinauralEcReference::left
                    ? gain : 1.0 / gain;
                assert(std::fabs(out.equalization_gain - expected_fit_gain) <
                       1.0e-4);

                // Swapping both target and masker ears must preserve the
                // residual-energy descriptor; the fitted reference may swap.
                float swap_tl[kN]{}, swap_tr[kN]{};
                float swap_ml[kN]{}, swap_mr[kN]{};
                for (std::size_t i = 0; i < kN; ++i) {
                    swap_tl[i] = tr[i]; swap_tr[i] = tl[i];
                    swap_ml[i] = mr[i]; swap_mr[i] = ml[i];
                }
                const double reference_target_residual =
                    out.target_residual_mean_square;
                const double reference_masker_residual =
                    out.masker_residual_mean_square;
                auto swapped = make_input(
                    swap_tl, swap_tr, swap_ml, swap_mr);
                BinauralEcResult swapped_out{};
                assert(estimate_binaural_ec(swapped, cfg, swapped_out));
                assert(std::fabs(swapped_out.target_residual_mean_square -
                                 reference_target_residual) < 1.0e-6);
                assert(std::fabs(swapped_out.masker_residual_mean_square -
                                 reference_masker_residual) < 1.0e-8);
            }
        }
    }

    // If target and masker share the same interaural transfer, the
    // masker-fitted transform must not manufacture target preservation.
    // The EC candidate should abstain when both components cancel together.
    {
        float shared_left[kN]{}, shared_right[kN]{};
        unsigned state = 0x7711u;
        constexpr int shared_delay = 2;
        constexpr double shared_gain = 1.3;
        for (std::size_t i = 0; i < kN; ++i) {
            state = state * 1664525u + 1013904223u;
            shared_left[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            const long long source =
                static_cast<long long>(i) - shared_delay;
            if (source >= 0 && source < static_cast<long long>(kN)) {
                shared_right[i] = static_cast<float>(
                    shared_left[static_cast<std::size_t>(source)] /
                    shared_gain);
            }
        }
        auto matched = make_input(
            shared_left, shared_right, shared_left, shared_right);
        BinauralBetterEarResult matched_better{};
        assert(estimate_binaural_better_ear(
            matched, cfg.better_ear, matched_better));
        assert(matched_better.status == BinauralBetterEarStatus::valid);
        assert(!estimate_binaural_ec(matched, cfg, out));
        assert(out.status == BinauralEcStatus::low_target_energy);

        // Small but resolvable target-only interaural perturbations must
        // survive the float-precision abstention floor across a level sweep.
        // This guards against turning the numerical floor into an overly
        // aggressive target gate for genuinely weak signals.
        const float perturbation_levels[] = {1.0e-4f, 1.0e-5f, 1.0e-6f};
        double previous_residual = std::numeric_limits<double>::infinity();
        for (float perturbation : perturbation_levels) {
            float perturbed_right[kN]{};
            for (std::size_t i = 0; i < kN; ++i) {
                perturbed_right[i] = shared_right[i] +
                    perturbation * static_cast<float>(
                        std::sin(0.193 * static_cast<double>(i)));
            }
            auto weak_target = make_input(
                shared_left, perturbed_right, shared_left, shared_right);
            assert(estimate_binaural_ec(weak_target, cfg, out));
            assert(out.status == BinauralEcStatus::valid);
            assert(out.target_residual_mean_square > 0.0);
            assert(out.target_residual_mean_square < previous_residual);
            previous_residual = out.target_residual_mean_square;
        }
    }

    // Alignment uncertainty is not an invitation to fit an EC transform.
    {
        auto uncertain = make_input(tl, tr, ml, mr);
        uncertain.target.alignment_uncertainty_seconds = 2.0e-6;
        assert(!estimate_binaural_ec(uncertain, cfg, out));
        assert(out.status == BinauralEcStatus::alignment_uncertain);
    }

    // Constant per-channel DC offsets must not alter the fitted AC
    // delay/gain or the centered residual-energy descriptor.
    {
        float dc_tl[kN]{}, dc_tr[kN]{}, dc_ml[kN]{}, dc_mr[kN]{};
        float base_m[kN]{}, base_t[kN]{};
        unsigned state = 0xdccafeu;
        constexpr int known_delay = 3;
        constexpr double known_gain = 1.4;
        for (std::size_t i = 0; i < kN; ++i) {
            state = state * 1664525u + 1013904223u;
            base_m[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            state = state * 1664525u + 1013904223u;
            base_t[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            dc_ml[i] = base_m[i];
            dc_tl[i] = base_t[i];
        }
        for (std::size_t i = 0; i < kN; ++i) {
            const long long source = static_cast<long long>(i) - known_delay;
            if (source >= 0 && source < static_cast<long long>(kN)) {
                const std::size_t j = static_cast<std::size_t>(source);
                dc_mr[i] = static_cast<float>(base_m[j] / known_gain);
                dc_tr[i] = static_cast<float>(-base_t[j] / known_gain);
            }
        }
        auto clean = make_input(dc_tl, dc_tr, dc_ml, dc_mr);
        BinauralEcResult clean_out{};
        assert(estimate_binaural_ec(clean, cfg, clean_out));
        for (std::size_t i = 0; i < kN; ++i) {
            dc_tl[i] += 0.37f; dc_tr[i] -= 0.21f;
            dc_ml[i] += 0.63f; dc_mr[i] -= 0.44f;
        }
        auto biased = make_input(dc_tl, dc_tr, dc_ml, dc_mr);
        assert(estimate_binaural_ec(biased, cfg, out));
        assert(out.equalization_delay_samples ==
               clean_out.equalization_delay_samples);
        // The symmetric EC objective has equivalent left/right parameter
        // representations. Float rounding after adding DC can change which
        // equivalent representation wins a near-tie, so compare canonical
        // physical gain rather than requiring the internal reference label.
        assert(std::fabs(canonical_gain(out) -
                         canonical_gain(clean_out)) < 1.0e-5);
        assert(std::fabs(out.masker_residual_mean_square -
                         clean_out.masker_residual_mean_square) < 1.0e-6);
        assert(std::fabs(out.target_residual_mean_square -
                         clean_out.target_residual_mean_square) < 1.0e-6);
    }

    // Explicit polarity metadata canonicalizes physically inverted channels
    // without modifying caller-owned sample buffers. Exercise every independent
    // left/right polarity combination for target and masker.
    {
        float base_tl[kN]{}, base_tr[kN]{}, base_ml[kN]{}, base_mr[kN]{};
        unsigned state = 0x91a2b3u;
        constexpr int delay = 2;
        constexpr double gain = 1.25;
        for (std::size_t i = 0; i < kN; ++i) {
            state = state * 1664525u + 1013904223u;
            base_tl[i] = static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            state = state * 1664525u + 1013904223u;
            base_ml[i] = static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            const long long source = static_cast<long long>(i) - delay;
            if (source >= 0 && source < static_cast<long long>(kN)) {
                const std::size_t j = static_cast<std::size_t>(source);
                base_tr[i] = -base_tl[j] / static_cast<float>(gain);
                base_mr[i] = base_ml[j] / static_cast<float>(gain);
            }
        }
        auto baseline_input = make_input(base_tl, base_tr, base_ml, base_mr);
        BinauralEcResult baseline{};
        assert(estimate_binaural_ec(baseline_input, cfg, baseline));
        assert(baseline.status == BinauralEcStatus::valid);
        for (unsigned target_mask = 0u; target_mask < 4u; ++target_mask) {
            for (unsigned masker_mask = 0u; masker_mask < 4u; ++masker_mask) {
                float p_tl[kN]{}, p_tr[kN]{}, p_ml[kN]{}, p_mr[kN]{};
                for (std::size_t i = 0; i < kN; ++i) {
                    p_tl[i] = (target_mask & 1u) ? -base_tl[i] : base_tl[i];
                    p_tr[i] = (target_mask & 2u) ? -base_tr[i] : base_tr[i];
                    p_ml[i] = (masker_mask & 1u) ? -base_ml[i] : base_ml[i];
                    p_mr[i] = (masker_mask & 2u) ? -base_mr[i] : base_mr[i];
                }
                auto polarity_input = make_input(p_tl, p_tr, p_ml, p_mr);
                polarity_input.target.left_polarity =
                    (target_mask & 1u) ? BinauralChannelPolarity::inverted
                                       : BinauralChannelPolarity::positive;
                polarity_input.target.right_polarity =
                    (target_mask & 2u) ? BinauralChannelPolarity::inverted
                                       : BinauralChannelPolarity::positive;
                polarity_input.masker.left_polarity =
                    (masker_mask & 1u) ? BinauralChannelPolarity::inverted
                                       : BinauralChannelPolarity::positive;
                polarity_input.masker.right_polarity =
                    (masker_mask & 2u) ? BinauralChannelPolarity::inverted
                                       : BinauralChannelPolarity::positive;
                BinauralEcResult polarity_out{};
                assert(estimate_binaural_ec(polarity_input, cfg, polarity_out));
                assert(polarity_out.status == BinauralEcStatus::valid);
                assert(polarity_out.reference == baseline.reference);
                assert(polarity_out.equalization_delay_samples ==
                       baseline.equalization_delay_samples);
                assert(std::fabs(polarity_out.equalization_gain -
                                 baseline.equalization_gain) < 1.0e-5);
                assert(std::fabs(polarity_out.masker_residual_mean_square -
                                 baseline.masker_residual_mean_square) < 1.0e-8);
                assert(std::fabs(polarity_out.target_residual_mean_square -
                                 baseline.target_residual_mean_square) < 1.0e-6);
            }
        }
    }

    // Decorrelated masker control: independent deterministic channels should
    // not be mistaken for a masker that can be strongly equalized and cancelled.
    {
        float independent_left[kN]{}, independent_right[kN]{};
        float target_left[kN]{}, target_right[kN]{};
        unsigned state = 0xdec0deu;
        double left_energy = 0.0, right_energy = 0.0;
        for (std::size_t i = 0; i < kN; ++i) {
            state = state * 1664525u + 1013904223u;
            independent_left[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            state = state * 1664525u + 1013904223u;
            independent_right[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            state = state * 1664525u + 1013904223u;
            target_left[i] =
                static_cast<float>((state >> 8) & 0xffffu) / 32768.0f - 1.0f;
            target_right[i] = -target_left[i];
            left_energy += static_cast<double>(independent_left[i]) *
                           independent_left[i];
            right_energy += static_cast<double>(independent_right[i]) *
                            independent_right[i];
        }
        auto decorrelated = make_input(
            target_left, target_right, independent_left, independent_right);
        cfg.maximum_delay_samples = 8u;
        cfg.internal_noise_mean_square = 1.0e-12;
        assert(estimate_binaural_ec(decorrelated, cfg, out));
        const double average_masker_energy =
            0.5 * (left_energy + right_energy) / static_cast<double>(kN);
        assert(out.masker_residual_mean_square >
               0.70 * average_masker_energy);

        // In an unsaturated, nonzero-residual case, common signal scaling
        // must preserve the SNR/release descriptor when the explicit
        // internal-noise power is scaled by the square of that gain.
        const double unscaled_candidate_snr = out.candidate_snr_db;
        const double unscaled_release = out.release_db;
        for (std::size_t i = 0; i < kN; ++i) {
            independent_left[i] *= 0.5f;
            independent_right[i] *= 0.5f;
            target_left[i] *= 0.5f;
            target_right[i] *= 0.5f;
        }
        cfg.internal_noise_mean_square *= 0.25;
        assert(estimate_binaural_ec(decorrelated, cfg, out));
        assert(!out.release_saturated);
        assert(std::fabs(out.candidate_snr_db - unscaled_candidate_snr) <
               1.0e-5);
        assert(std::fabs(out.release_db - unscaled_release) < 1.0e-5);
    }

    // Search-bound diagnostics: touching the configured delay or gain limit
    // is reported even when the bounded candidate remains numerically valid.
    {
        float bound_tl[kN]{}, bound_tr[kN]{}, bound_ml[kN]{}, bound_mr[kN]{};
        for (std::size_t i = 0; i < kN; ++i) {
            const float sample = static_cast<float>(
                0.7 * std::sin(0.071 * static_cast<double>(i)) +
                0.3 * std::sin(0.113 * static_cast<double>(i)));
            bound_tl[i] = sample;
            bound_tr[i] = -sample;
            bound_ml[i] = sample;
            bound_mr[i] = sample;
        }
        auto bounded = make_input(bound_tl, bound_tr, bound_ml, bound_mr);
        cfg.maximum_delay_samples = 2u;
        cfg.minimum_gain = 0.25;
        cfg.maximum_gain = 4.0;
        assert(estimate_binaural_ec(bounded, cfg, out));
        assert(out.status == BinauralEcStatus::valid);
        assert(!out.delay_search_saturated);
        assert(!out.gain_saturated);

        // A zero-width delay search has no nonzero boundary to saturate.
        cfg.maximum_delay_samples = 0u;
        assert(estimate_binaural_ec(bounded, cfg, out));
        assert(!out.delay_search_saturated);
        cfg.maximum_delay_samples = 2u;

        // A nonzero interaural delay larger than the configured search window
        // must expose the delay boundary rather than silently implying resolution.
        for (std::size_t i = 0; i < kN; ++i) {
            const long long source = static_cast<long long>(i) - 5;
            bound_mr[i] = source >= 0 && source < static_cast<long long>(kN)
                ? bound_ml[static_cast<std::size_t>(source)] : 0.0f;
        }
        bounded = make_input(bound_tl, bound_tr, bound_ml, bound_mr);
        assert(estimate_binaural_ec(bounded, cfg, out));
        assert(out.delay_search_saturated);

        // Physical channel inversion plus matching polarity metadata must
        // preserve the same boundary diagnostic (not hide a saturated fit).
        for (std::size_t i = 0; i < kN; ++i) bound_mr[i] = -bound_mr[i];
        bounded.masker.right_polarity = BinauralChannelPolarity::inverted;
        assert(estimate_binaural_ec(bounded, cfg, out));
        assert(out.delay_search_saturated);

        // A gain ratio outside the configured interval is likewise surfaced.
        for (std::size_t i = 0; i < kN; ++i) {
            bound_mr[i] = bound_ml[i] / 8.0f;
        }
        bounded = make_input(bound_tl, bound_tr, bound_ml, bound_mr);
        assert(estimate_binaural_ec(bounded, cfg, out));
        assert(out.gain_saturated);
    }

    // Invalid bounds and invalid samples fail closed.
    cfg.maximum_delay_samples = 129u;
    assert(!estimate_binaural_ec(input, cfg, out));
    assert(out.status == BinauralEcStatus::invalid_input);
    cfg.maximum_delay_samples = 8u;
    cfg.minimum_gain = 0.0;
    assert(!estimate_binaural_ec(input, cfg, out));
    assert(out.status == BinauralEcStatus::invalid_input);
    cfg.minimum_gain = 0.25;
    tl[0] = std::numeric_limits<float>::quiet_NaN();
    assert(!estimate_binaural_ec(input, cfg, out));
    assert(out.status == BinauralEcStatus::invalid_input);
    return 0;
}
