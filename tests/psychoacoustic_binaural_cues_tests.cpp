#include "psychoacoustic_binaural_cues.h"

#include <cassert>
#include <cmath>
#include <cstddef>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr std::size_t kN = 512u;
void make_noise(float* out, std::size_t n, unsigned seed) {
    unsigned state = seed;
    for (std::size_t i = 0; i < n; ++i) {
        state = state * 1664525u + 1013904223u;
        out[i] = static_cast<float>(
            static_cast<double>((state >> 8) & 0x00ffffffu) /
            8388608.0 - 1.0);
    }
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
