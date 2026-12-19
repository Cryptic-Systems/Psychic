#include "psychoacoustic_binaural_better_ear.h"

#include <cassert>
#include <cmath>
#include <cstddef>
#include <limits>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr std::size_t kN = 256u;

void fill(float* out, std::size_t n, float value) {
    for (std::size_t i = 0; i < n; ++i) out[i] = value;
}

BinauralMaskingInput make_input(
    const float* target_left, const float* target_right,
    const float* masker_left, const float* masker_right) {
    BinauralMaskingInput input{};
    input.target.left_samples = target_left;
    input.target.right_samples = target_right;
    input.target.frame_count = kN;
    input.target.left_sample_rate_hz = 48000.0;
    input.target.right_sample_rate_hz = 48000.0;
    input.masker.left_samples = masker_left;
    input.masker.right_samples = masker_right;
    input.masker.frame_count = kN;
    input.masker.left_sample_rate_hz = 48000.0;
    input.masker.right_sample_rate_hz = 48000.0;
    return input;
}
}

int main() {
    float tl[kN]{}, tr[kN]{}, ml[kN]{}, mr[kN]{};
    BinauralBetterEarConfig cfg{};
    BinauralBetterEarResult result{};

    // Scalar oracle: target amplitude 0.5, masker amplitude 0.25 gives
    // 6.0205999 dB SNR in both ears.
    fill(tl, kN, 0.5f); fill(tr, kN, 0.5f);
    fill(ml, kN, 0.25f); fill(mr, kN, 0.25f);
    auto input = make_input(tl, tr, ml, mr);
    assert(estimate_binaural_better_ear(input, cfg, result));
    assert(result.status == BinauralBetterEarStatus::valid);
    assert(std::fabs(result.left_snr_db - 6.020599913279624) < 1.0e-5);
    assert(std::fabs(result.right_snr_db - result.left_snr_db) < 1.0e-12);
    assert(result.better_ear == BinauralBetterEarChannel::left);

    // Unequal ears: right is better by exactly 6.0206 dB.
    fill(tl, kN, 0.25f); fill(tr, kN, 0.5f);
    fill(ml, kN, 0.5f); fill(mr, kN, 0.25f);
    assert(estimate_binaural_better_ear(input, cfg, result));
    assert(result.better_ear == BinauralBetterEarChannel::right);
    assert(std::fabs(result.better_ear_snr_db - 6.020599913279624) < 1.0e-5);

    // Swapping ears preserves the better-ear value and swaps per-ear SNRs.
    BinauralMaskingInput swapped = input;
    swapped.target.left_samples = tr; swapped.target.right_samples = tl;
    swapped.masker.left_samples = mr; swapped.masker.right_samples = ml;
    BinauralBetterEarResult swapped_result{};
    assert(estimate_binaural_better_ear(swapped, cfg, swapped_result));
    assert(std::fabs(swapped_result.better_ear_snr_db -
                     result.better_ear_snr_db) < 1.0e-12);
    assert(std::fabs(swapped_result.left_snr_db - result.right_snr_db) < 1.0e-12);
    assert(std::fabs(swapped_result.right_snr_db - result.left_snr_db) < 1.0e-12);

    // Common gain on target and masker in both ears leaves all SNRs unchanged.
    const double reference = result.better_ear_snr_db;
    for (std::size_t i = 0; i < kN; ++i) {
        tl[i] *= 0.1f; tr[i] *= 0.1f;
        ml[i] *= 0.1f; mr[i] *= 0.1f;
    }
    assert(estimate_binaural_better_ear(input, cfg, result));
    assert(std::fabs(result.better_ear_snr_db - reference) < 1.0e-5);

    // Zero/near-zero target energy abstains.
    fill(tl, kN, 0.0f);
    assert(!estimate_binaural_better_ear(input, cfg, result));
    assert(result.status == BinauralBetterEarStatus::low_target_energy);

    // Restore target; zero masker energy abstains rather than returning +inf.
    fill(tl, kN, 0.5f); fill(ml, kN, 0.0f);
    assert(!estimate_binaural_better_ear(input, cfg, result));
    assert(result.status == BinauralBetterEarStatus::low_masker_energy);

    // Frame mismatch and cross-component timing mismatch fail closed.
    fill(ml, kN, 0.25f);
    input.masker.frame_count = kN - 1u;
    assert(!estimate_binaural_better_ear(input, cfg, result));
    assert(result.status == BinauralBetterEarStatus::invalid_input);
    input.masker.frame_count = kN;
    input.masker.right_start_time_seconds = 2.0e-6;
    assert(!estimate_binaural_better_ear(input, cfg, result));
    assert(result.status == BinauralBetterEarStatus::alignment_uncertain);
    input.masker.right_start_time_seconds = 0.0;

    // Non-finite samples and invalid thresholds are rejected.
    ml[0] = std::numeric_limits<float>::quiet_NaN();
    assert(!estimate_binaural_better_ear(input, cfg, result));
    assert(result.status == BinauralBetterEarStatus::invalid_input);
    ml[0] = 0.25f;
    cfg.minimum_mean_square = 0.0;
    assert(!estimate_binaural_better_ear(input, cfg, result));
    assert(result.status == BinauralBetterEarStatus::invalid_input);
    cfg.minimum_mean_square = 1.0e-20;

    // Controlled 4x4x4x4 amplitude matrix. The expected per-ear SNR is
    // calculated independently from the known scalar amplitudes; selection
    // must follow the ratio, not target loudness or masker loudness alone.
    const float levels[] = {0.10f, 0.20f, 0.40f, 0.80f};
    constexpr double kDbPerLn = 8.685889638065036553;
    for (float target_left : levels) {
        for (float target_right : levels) {
            for (float masker_left : levels) {
                for (float masker_right : levels) {
                    fill(tl, kN, target_left);
                    fill(tr, kN, target_right);
                    fill(ml, kN, masker_left);
                    fill(mr, kN, masker_right);
                    assert(estimate_binaural_better_ear(input, cfg, result));
                    const double expected_left =
                        kDbPerLn * (std::log(static_cast<double>(target_left)) -
                                    std::log(static_cast<double>(masker_left)));
                    const double expected_right =
                        kDbPerLn * (std::log(static_cast<double>(target_right)) -
                                    std::log(static_cast<double>(masker_right)));
                    assert(std::fabs(result.left_snr_db - expected_left) < 2.0e-5);
                    assert(std::fabs(result.right_snr_db - expected_right) < 2.0e-5);
                    const bool right_is_better =
                        expected_right > expected_left + 1.0e-12;
                    assert(result.better_ear ==
                        (right_is_better ? BinauralBetterEarChannel::right
                                         : BinauralBetterEarChannel::left));
                    const double expected_best =
                        right_is_better ? expected_right : expected_left;
                    assert(std::fabs(result.better_ear_snr_db - expected_best) < 2.0e-5);
                }
            }
        }
    }

    // Independent target scaling raises only that ear's SNR by 6.0206 dB;
    // independent masker scaling lowers only that ear's SNR by 6.0206 dB.
    fill(tl, kN, 0.2f); fill(tr, kN, 0.2f);
    fill(ml, kN, 0.2f); fill(mr, kN, 0.2f);
    assert(estimate_binaural_better_ear(input, cfg, result));
    const double base_left = result.left_snr_db;
    const double base_right = result.right_snr_db;
    fill(tl, kN, 0.4f);
    assert(estimate_binaural_better_ear(input, cfg, result));
    assert(std::fabs(result.left_snr_db - (base_left + 6.020599913279624)) < 1.0e-5);
    assert(std::fabs(result.right_snr_db - base_right) < 1.0e-12);
    fill(tl, kN, 0.2f); fill(mr, kN, 0.4f);
    assert(estimate_binaural_better_ear(input, cfg, result));
    assert(std::fabs(result.left_snr_db - base_left) < 1.0e-12);
    assert(std::fabs(result.right_snr_db - (base_right - 6.020599913279624)) < 1.0e-5);

    return 0;
}
