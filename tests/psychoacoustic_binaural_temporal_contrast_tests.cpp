#include "psychoacoustic_binaural_temporal_contrast.h"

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

void delay_integer(const float* source, float* destination,
                   std::size_t n, int delay) {
    for (std::size_t i = 0; i < n; ++i) {
        const long index = static_cast<long>(i) - delay;
        destination[i] = index >= 0 && index < static_cast<long>(n)
            ? source[static_cast<std::size_t>(index)] : 0.0f;
    }
}

BinauralPairedInput pair(float* left, float* right) {
    BinauralPairedInput value{};
    value.left_samples = left;
    value.right_samples = right;
    value.frame_count = kN;
    value.left_sample_rate_hz = 48000.0;
    value.right_sample_rate_hz = 48000.0;
    return value;
}
}

int main() {
    float target_left[kN]{}, target_right[kN]{};
    float masker_left[kN]{}, masker_right[kN]{};
    float swapped_target[kN]{}, swapped_masker[kN]{};

    make_noise(target_left, kN, 101u);
    make_noise(masker_left, kN, 202u);
    delay_integer(target_left, target_right, kN, 5);
    delay_integer(masker_left, masker_right, kN, -3);

    BinauralMaskingInput input{};
    input.target = pair(target_left, target_right);
    input.masker = pair(masker_left, masker_right);
    BinauralTemporalContrastConfig config{};
    config.cue.minimum_itd_peak_correlation = 0.20;

    BinauralTemporalContrastResult result{};
    assert(estimate_binaural_temporal_contrast(input, config, result));
    assert(result.status == BinauralTemporalContrastStatus::valid);
    assert(result.target.lag_samples == 5);
    assert(result.masker.lag_samples == -3);
    assert(std::fabs(result.signed_lag_separation_samples - 8.0) < 0.05);
    assert(std::fabs(result.absolute_lag_separation_samples - 8.0) < 0.05);
    assert(std::fabs(result.peak_magnitude_contrast -
        (std::fabs(result.target.peak_correlation) -
         std::fabs(result.masker.peak_correlation))) < 1.0e-12);

    // A common absolute-time translation of every channel preserves
    // interaural lag contrast and correlation-peak contrast. Keep the sample
    // windows intact: shifting finite arrays with zero fill would crop one
    // edge and change the estimator's analysis window.
    constexpr double common_time_shift_seconds = 7.0 / 48000.0;
    BinauralMaskingInput common_shifted{};
    common_shifted.target = pair(target_left, target_right);
    common_shifted.masker = pair(masker_left, masker_right);
    common_shifted.target.left_start_time_seconds += common_time_shift_seconds;
    common_shifted.target.right_start_time_seconds += common_time_shift_seconds;
    common_shifted.masker.left_start_time_seconds += common_time_shift_seconds;
    common_shifted.masker.right_start_time_seconds += common_time_shift_seconds;
    BinauralTemporalContrastResult common_result{};
    assert(estimate_binaural_temporal_contrast(common_shifted, config, common_result));
    assert(std::fabs(common_result.signed_lag_separation_samples -
                     result.signed_lag_separation_samples) < 0.05);
    assert(std::fabs(common_result.peak_magnitude_contrast -
                     result.peak_magnitude_contrast) < 1.0e-12);

    // Swapping both ears reverses each signed lag and the signed contrast,
    // while preserving the magnitude of their separation.
    for (std::size_t i = 0; i < kN; ++i) {
        swapped_target[i] = target_left[i];
        swapped_masker[i] = masker_left[i];
    }
    input.target = pair(target_right, swapped_target);
    input.masker = pair(masker_right, swapped_masker);
    BinauralTemporalContrastResult swapped{};
    assert(estimate_binaural_temporal_contrast(input, config, swapped));
    assert(swapped.target.lag_samples == -5);
    assert(swapped.masker.lag_samples == 3);
    assert(std::fabs(swapped.signed_lag_separation_samples + 8.0) < 0.05);
    assert(std::fabs(swapped.absolute_lag_separation_samples -
                     result.absolute_lag_separation_samples) < 0.05);

    // A common gain applied to all four streams leaves normalized temporal
    // structure and the contrast unchanged, while retaining adequate energy.
    input.target = pair(target_left, target_right);
    input.masker = pair(masker_left, masker_right);
    for (std::size_t i = 0; i < kN; ++i) {
        target_left[i] *= 0.25f; target_right[i] *= 0.25f;
        masker_left[i] *= 0.25f; masker_right[i] *= 0.25f;
    }
    BinauralTemporalContrastResult scaled{};
    assert(estimate_binaural_temporal_contrast(input, config, scaled));
    assert(std::fabs(scaled.signed_lag_separation_samples -
                     result.signed_lag_separation_samples) < 0.05);

    // Misaligned target/masker channel windows are not compared.
    input.masker.right_start_time_seconds = 5.0e-6;
    BinauralTemporalContrastResult misaligned{};
    assert(!estimate_binaural_temporal_contrast(input, config, misaligned));
    assert(misaligned.status ==
           BinauralTemporalContrastStatus::alignment_mismatch);
    input.masker.right_start_time_seconds = 0.0;

    // Matching interaural skew is not sufficient: target and masker must also
    // describe the same absolute analysis window.
    input.masker.left_start_time_seconds = 0.01;
    input.masker.right_start_time_seconds = 0.01;
    BinauralTemporalContrastResult window_mismatch{};
    assert(!estimate_binaural_temporal_contrast(input, config, window_mismatch));
    assert(window_mismatch.status ==
           BinauralTemporalContrastStatus::alignment_mismatch);
    input.masker.left_start_time_seconds = 0.0;
    input.masker.right_start_time_seconds = 0.0;

    // Periodic target correlation is ambiguous: preserve that reason and
    // abstain rather than manufacture a temporal contrast.
    constexpr double pi = 3.14159265358979323846;
    for (std::size_t i = 0; i < kN; ++i) {
        target_left[i] = static_cast<float>(
            std::sin(2.0 * pi * static_cast<double>(i) / 8.0));
        target_right[i] = i >= 2u ? target_left[i - 2u] : 0.0f;
    }
    input.target = pair(target_left, target_right);
    BinauralTemporalContrastResult ambiguous{};
    assert(!estimate_binaural_temporal_contrast(input, config, ambiguous));
    assert(ambiguous.status ==
           BinauralTemporalContrastStatus::target_unavailable);
    assert(ambiguous.target.status == BinauralCueStatus::ambiguous_peak);

    // Silence in either component must not become a valid comparison.
    for (std::size_t i = 0; i < kN; ++i)
        target_left[i] = target_right[i] = 0.0f;
    input.target = pair(target_left, target_right);
    BinauralTemporalContrastResult silent{};
    assert(!estimate_binaural_temporal_contrast(input, config, silent));
    assert(silent.status ==
           BinauralTemporalContrastStatus::target_unavailable);
    assert(silent.target.status == BinauralCueStatus::low_energy);

    return 0;
}
