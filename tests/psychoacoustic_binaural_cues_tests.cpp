#include "psychoacoustic_binaural_cues.h"

#include <cassert>
#include <cmath>
#include <cstddef>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr std::size_t kN = 512u;
float sinc(double x) {
    if (std::fabs(x) < 1.0e-12) return 1.0f;
    constexpr double pi = 3.14159265358979323846;
    return static_cast<float>(std::sin(pi * x) / (pi * x));
}
void apply_fractional_delay(const float* source, float* destination,
                            std::size_t n, double delay) {
    for (std::size_t i = 0; i < n; ++i) {
        const double position = static_cast<double>(i) - delay;
        const long center = static_cast<long>(std::floor(position));
        double sum = 0.0, weights = 0.0;
        for (long tap = -11; tap <= 12; ++tap) {
            const long index = center + tap;
            if (index < 0 || index >= static_cast<long>(n)) continue;
            const double d = position - static_cast<double>(index);
            const double wpos = static_cast<double>(tap) / 12.0;
            const double window = 0.5 + 0.5 * std::cos(
                3.14159265358979323846 * wpos);
            const double weight = static_cast<double>(sinc(d)) * window;
            sum += source[static_cast<std::size_t>(index)] * weight;
            weights += weight;
        }
        destination[i] = std::fabs(weights) > 1.0e-12
            ? static_cast<float>(sum / weights) : 0.0f;
    }
}

void make_noise(float* out, std::size_t n, unsigned seed) {
    unsigned state = seed;
    for (std::size_t i = 0; i < n; ++i) {
        state = state * 1664525u + 1013904223u;
        out[i] = static_cast<float>(
            static_cast<double>((state >> 8) & 0x00ffffffu) /
            8388608.0 - 1.0);
    }
}

void make_bandlimited_noise(float* out, std::size_t n, unsigned seed) {
    float raw[kN]{};
    make_noise(raw, n, seed);
    if (n == 0u) return;
    out[0] = raw[0];
    for (std::size_t i = 1; i < n; ++i)
        out[i] = 0.5f * (raw[i - 1u] + raw[i]);
}
}

int main() {
    float left[kN]{}, right[kN]{}, swapped[kN]{};
    BinauralPairedInput in{};
    in.left_samples = left; in.right_samples = right; in.frame_count = kN;
    in.left_sample_rate_hz = 48000.0; in.right_sample_rate_hz = 48000.0;
    BinauralCueConfig cfg{};

    // ILD scalar oracle: a 2:1 amplitude ratio is 6.0205999 dB.
    make_noise(left, kN, 17u);
    for (std::size_t i = 0; i < kN; ++i) right[i] = left[i] * 0.5f;
    BinauralIldResult ild{};
    assert(estimate_binaural_ild(in, cfg, ild));
    assert(ild.status == BinauralCueStatus::valid);
    assert(std::fabs(ild.ild_db - 6.020599913279624) < 1.0e-5);
    in.left_samples = right; in.right_samples = left;
    BinauralIldResult swapped_ild{};
    assert(estimate_binaural_ild(in, cfg, swapped_ild));
    assert(std::fabs(ild.ild_db + swapped_ild.ild_db) < 1.0e-10);

    // Coherence is symmetric under channel swap and polarity-sensitive.
    make_noise(left, kN, 123u);
    for (std::size_t i = 0; i < kN; ++i) right[i] = left[i];
    in.left_samples = left; in.right_samples = right;
    BinauralCoherenceResult coh{};
    assert(estimate_interaural_coherence(in, cfg, coh));
    assert(std::fabs(coh.zero_lag_correlation - 1.0) < 1.0e-12);
    for (std::size_t i = 0; i < kN; ++i) right[i] = -left[i];
    assert(estimate_interaural_coherence(in, cfg, coh));
    assert(std::fabs(coh.zero_lag_correlation + 1.0) < 1.0e-12);
    in.left_samples = right; in.right_samples = left;
    assert(estimate_interaural_coherence(in, cfg, coh));
    assert(std::fabs(coh.zero_lag_correlation + 1.0) < 1.0e-12);

    // Common-mode gain must not change ILD.
    make_noise(left, kN, 17u);
    for (std::size_t i = 0; i < kN; ++i) right[i] = left[i] * 0.5f;
    in.left_samples = left; in.right_samples = right;
    BinauralIldResult reference_ild{};
    BinauralIldResult scaled_ild{};
    assert(estimate_binaural_ild(in, cfg, reference_ild));
    for (std::size_t i = 0; i < kN; ++i) {
        left[i] *= 0.01f;
        right[i] *= 0.01f;
    }
    assert(estimate_binaural_ild(in, cfg, scaled_ild));
    assert(std::fabs(scaled_ild.ild_db - reference_ild.ild_db) < 1.0e-4);

    // DC offsets must not masquerade as interaural coherence.
    make_noise(left, kN, 456u);
    for (std::size_t i = 0; i < kN; ++i) {
        left[i] += 2.0f;
        right[i] = left[i] - 5.0f;
    }
    in.left_samples = left; in.right_samples = right;
    assert(estimate_interaural_coherence(in, cfg, coh));
    assert(std::fabs(coh.zero_lag_correlation - 1.0) < 1.0e-6);

    // Adequate-energy but weakly correlated streams are not "low energy".
    // They must report a distinct confidence/observability failure.
    make_noise(left, kN, 710u);
    make_noise(right, kN, 711u);
    in.left_samples = left; in.right_samples = right;
    BinauralItdResult weak_correlation{};
    cfg.minimum_itd_peak_correlation = 0.20;
    assert(!estimate_binaural_itd(in, cfg, weak_correlation));
    assert(weak_correlation.status == BinauralCueStatus::weak_correlation);
    cfg.minimum_itd_peak_correlation = 0.10;

    // A periodic waveform has multiple comparable delay peaks: abstain.
    constexpr double kPi = 3.14159265358979323846;
    for (std::size_t i = 0; i < kN; ++i) {
        left[i] = static_cast<float>(std::sin(
            2.0 * kPi * static_cast<double>(i) / 8.0));
        right[i] = i >= 2u ? left[i - 2u] : 0.0f;
    }
    in.left_samples = left; in.right_samples = right;
    BinauralItdResult periodic_itd{};
    assert(!estimate_binaural_itd(in, cfg, periodic_itd));
    assert(periodic_itd.status == BinauralCueStatus::ambiguous_peak);
    assert(!periodic_itd.fractional_refinement_valid);

    // Invalid estimator thresholds fail closed.
    BinauralCueConfig invalid_cfg = cfg;
    invalid_cfg.itd_ambiguity_ratio = 1.5;
    assert(!estimate_binaural_itd(in, invalid_cfg, periodic_itd));
    assert(periodic_itd.status == BinauralCueStatus::invalid_input);

    // Integer ITD oracle from seeded aperiodic data; positive means right late.
    make_noise(left, kN, 991u);
    for (std::size_t i = 0; i < kN; ++i)
        right[i] = i >= 5u ? left[i - 5u] : 0.0f;
    in.left_samples = left; in.right_samples = right;
    BinauralItdResult itd{};
    assert(estimate_binaural_itd(in, cfg, itd));
    assert(itd.lag_samples == 5);
    assert(std::fabs(itd.delay_seconds - 5.0 / 48000.0) < 1.0e-12);
    for (std::size_t i = 0; i < kN; ++i) swapped[i] = left[i];
    in.left_samples = right; in.right_samples = swapped;
    BinauralItdResult reverse_itd{};
    assert(estimate_binaural_itd(in, cfg, reverse_itd));
    assert(reverse_itd.lag_samples == -itd.lag_samples);

    // Exercise both signs and the configured search boundaries.
    const int boundary_delays[] = {-24, -23, -1, 0, 1, 23, 24};
    cfg.maximum_itd_lag_samples = 24u;
    for (const int delay : boundary_delays) {
        make_noise(left, kN, 700u + static_cast<unsigned>(delay + 24));
        for (std::size_t i = 0; i < kN; ++i) {
            const long source = static_cast<long>(i) - delay;
            right[i] = source >= 0 && source < static_cast<long>(kN)
                ? left[static_cast<std::size_t>(source)] : 0.0f;
        }
        in.left_samples = left;
        in.right_samples = right;
        BinauralItdResult boundary{};
        assert(estimate_binaural_itd(in, cfg, boundary));
        assert(boundary.lag_samples == delay);
        if (delay == -24 || delay == 24) {
            // A peak pinned to the search edge has no two-sided neighborhood;
            // retain the integer result and explicitly abstain from refinement.
            assert(!boundary.fractional_refinement_valid);
        }
    }

    // The ITD estimator must reject sub-threshold energy, not report a
    // high normalized correlation from a nearly silent pair.
    make_noise(left, kN, 991u);
    for (std::size_t i = 0; i < kN; ++i) {
        left[i] *= 1.0e-12f;
        right[i] = i >= 5u ? left[i - 5u] : 0.0f;
    }
    in.left_samples = left;
    in.right_samples = right;
    BinauralItdResult quiet_itd{};
    assert(!estimate_binaural_itd(in, cfg, quiet_itd));
    assert(quiet_itd.status == BinauralCueStatus::low_energy);

    // A large constant offset must not change the sample-domain delay.
    make_noise(left, kN, 991u);
    for (std::size_t i = 0; i < kN; ++i) {
        right[i] = i >= 5u ? left[i - 5u] : 0.0f;
        left[i] += 3.0f;
        right[i] -= 2.0f;
    }
    in.left_samples = left;
    in.right_samples = right;
    BinauralItdResult offset_itd{};
    assert(estimate_binaural_itd(in, cfg, offset_itd));
    assert(offset_itd.lag_samples == 5);

    // Common-mode scaling preserves normalized ITD/coherence away from
    // the configured energy floor.
    make_noise(left, kN, 31337u);
    for (std::size_t i = 0; i < kN; ++i)
        right[i] = i >= 7u ? left[i - 7u] : 0.0f;
    in.left_samples = left; in.right_samples = right;
    BinauralItdResult gain_reference{};
    assert(estimate_binaural_itd(in, cfg, gain_reference));
    BinauralCoherenceResult gain_coherence_reference{};
    assert(estimate_interaural_coherence(in, cfg, gain_coherence_reference));
    for (std::size_t i = 0; i < kN; ++i) {
        left[i] *= 0.25f;
        right[i] *= 0.25f;
    }
    BinauralItdResult gain_scaled{};
    assert(estimate_binaural_itd(in, cfg, gain_scaled));
    assert(gain_scaled.lag_samples == gain_reference.lag_samples);
    BinauralCoherenceResult gain_coherence_scaled{};
    assert(estimate_interaural_coherence(in, cfg, gain_coherence_scaled));
    assert(std::fabs(gain_coherence_scaled.zero_lag_correlation -
                     gain_coherence_reference.zero_lag_correlation) < 1.0e-6);

    // Timestamp alignment metadata is surfaced separately and is not
    // silently folded into the sample-domain correlation lag.
    make_noise(left, kN, 991u);
    for (std::size_t i = 0; i < kN; ++i)
        right[i] = i >= 5u ? left[i - 5u] : 0.0f;
    in.left_samples = left; in.right_samples = right;
    in.left_start_time_seconds = 0.0;
    in.right_start_time_seconds = 0.5e-6;
    BinauralItdResult timestamped{};
    assert(estimate_binaural_itd(in, cfg, timestamped));
    assert(timestamped.lag_samples == 5);
    assert(std::fabs(timestamped.delay_seconds - 5.0 / 48000.0) < 1.0e-12);
    assert(std::fabs(timestamped.signed_channel_start_offset_seconds -
                     0.5e-6) < 1.0e-15);
    in.left_start_time_seconds = 0.0;
    in.right_start_time_seconds = 0.0;

    // Fractional-delay fixtures use deterministic band-limited noise so the
    // correlation peak has finite bandwidth for parabolic interpolation.
    cfg.maximum_itd_lag_samples = 24u;
    const double fractional_delays[] = {-3.35, -0.40, 0.40, 3.35};
    for (const double delay : fractional_delays) {
        make_bandlimited_noise(left, kN, 8123u);
        apply_fractional_delay(left, right, kN, delay);
        in.left_samples = left; in.right_samples = right;
        BinauralItdResult fractional{};
        assert(estimate_binaural_itd(in, cfg, fractional));
        assert(fractional.fractional_refinement_valid);
        assert(std::fabs(fractional.fractional_lag_samples - delay) < 0.20);
    }

    // Repeat the fractional-delay oracle across independent deterministic
    // noise seeds. This checks that the interpolation tolerance is not tied
    // to one favorable realization or one side of the integer peak.
    const unsigned fractional_seeds[] = {991u, 31337u, 0x5a17u};
    for (const unsigned seed : fractional_seeds) {
        for (const double delay : fractional_delays) {
            make_bandlimited_noise(left, kN, seed);
            apply_fractional_delay(left, right, kN, delay);
            in.left_samples = left;
            in.right_samples = right;
            BinauralItdResult swept{};
            assert(estimate_binaural_itd(in, cfg, swept));
            assert(swept.fractional_refinement_valid);
            assert(std::fabs(swept.fractional_lag_samples - delay) < 0.20);
        }
    }

    // Fractional ITD should be invariant to common-mode gain when the
    // scaled pair remains above the configured energy floor.
    make_bandlimited_noise(left, kN, 0x5a17u);
    apply_fractional_delay(left, right, kN, 2.40);
    in.left_samples = left;
    in.right_samples = right;
    BinauralItdResult fractional_gain_reference{};
    assert(estimate_binaural_itd(in, cfg, fractional_gain_reference));
    assert(fractional_gain_reference.fractional_refinement_valid);
    for (std::size_t i = 0; i < kN; ++i) {
        left[i] *= 0.25f;
        right[i] *= 0.25f;
    }
    BinauralItdResult fractional_gain_scaled{};
    assert(estimate_binaural_itd(in, cfg, fractional_gain_scaled));
    assert(fractional_gain_scaled.fractional_refinement_valid);
    assert(std::fabs(fractional_gain_scaled.fractional_lag_samples -
                     fractional_gain_reference.fractional_lag_samples) < 0.02);

    // Fractional estimate reverses sign when the ears are swapped.
    make_bandlimited_noise(left, kN, 8123u);
    apply_fractional_delay(left, right, kN, 2.40);
    in.left_samples = left; in.right_samples = right;
    BinauralItdResult fractional_forward{};
    assert(estimate_binaural_itd(in, cfg, fractional_forward));
    for (std::size_t i = 0; i < kN; ++i) swapped[i] = left[i];
    in.left_samples = right; in.right_samples = swapped;
    BinauralItdResult fractional_reverse{};
    assert(estimate_binaural_itd(in, cfg, fractional_reverse));
    assert(fractional_reverse.fractional_refinement_valid);
    assert(std::fabs(fractional_reverse.fractional_lag_samples +
                     fractional_forward.fractional_lag_samples) < 0.10);

    // Degenerate windows fail closed.
    for (std::size_t i = 0; i < kN; ++i) left[i] = right[i] = 0.0f;
    in.left_samples = left; in.right_samples = right;
    assert(!estimate_binaural_ild(in, cfg, ild));
    assert(ild.status == BinauralCueStatus::low_energy);
    assert(!estimate_interaural_coherence(in, cfg, coh));
    assert(coh.status == BinauralCueStatus::low_energy);
    assert(!estimate_binaural_itd(in, cfg, itd));
    return 0;
}
