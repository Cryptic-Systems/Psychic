#include "psychoacoustic_binaural_ec.h"
#include "psychoacoustic_binaural_temporal_contrast.h"

#include <cassert>
#include <cmath>
#include <cstddef>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr std::size_t kN = 512u;

void make_noise(float* out, unsigned seed) {
    unsigned state = seed;
    for (std::size_t i = 0; i < kN; ++i) {
        state = state * 1664525u + 1013904223u;
        out[i] = static_cast<float>(
            static_cast<double>((state >> 8) & 0x00ffffffu) /
            8388608.0 - 1.0);
    }
}

void delay(const float* source, float* destination, int samples) {
    for (std::size_t i = 0; i < kN; ++i) {
        const long index = static_cast<long>(i) - samples;
        destination[i] = index >= 0 && index < static_cast<long>(kN)
            ? source[static_cast<std::size_t>(index)] : 0.0f;
    }
}

BinauralPairedInput pair(const float* left, const float* right) {
    BinauralPairedInput p{};
    p.left_samples = left;
    p.right_samples = right;
    p.frame_count = kN;
    p.left_sample_rate_hz = p.right_sample_rate_hz = 48000.0;
    return p;
}

BinauralMaskingInput make_scene(
    const float* target_left, const float* target_right,
    const float* masker_left, const float* masker_right) {
    BinauralMaskingInput scene{};
    scene.target = pair(target_left, target_right);
    scene.masker = pair(masker_left, masker_right);
    return scene;
}
}

int main() {
    float target_base[kN]{}, masker_base[kN]{};
    float target_left[kN]{}, target_right[kN]{};
    float masker_left[kN]{}, masker_right[kN]{};
    float swap_target_left[kN]{}, swap_masker_left[kN]{};

    make_noise(target_base, 0x1234u);
    make_noise(masker_base, 0x9876u);
    for (std::size_t i = 0; i < kN; ++i) {
        target_left[i] = target_base[i];
        masker_left[i] = masker_base[i];
    }

    BinauralEcConfig ec_config{};
    ec_config.maximum_delay_samples = 8u;
    BinauralTemporalContrastConfig contrast_config{};
    contrast_config.cue.minimum_itd_peak_correlation = 0.20;

    // Held-out control: target and masker share the same interaural delay.
    // The temporal comparison should report no lag separation; EC must not
    // manufacture target preservation when its masker-fitted transform also
    // cancels the target.
    delay(target_left, target_right, -3);
    delay(masker_left, masker_right, -3);
    auto matched_scene = make_scene(
        target_left, target_right, masker_left, masker_right);

    BinauralTemporalContrastResult matched_contrast{};
    assert(estimate_binaural_temporal_contrast(
        matched_scene, contrast_config, matched_contrast));
    assert(matched_contrast.status == BinauralTemporalContrastStatus::valid);
    assert(matched_contrast.target.lag_samples == -3);
    assert(matched_contrast.masker.lag_samples == -3);
    assert(std::fabs(matched_contrast.signed_lag_separation_samples) < 0.05);

    BinauralEcResult matched_ec{};
    assert(!estimate_binaural_ec(matched_scene, ec_config, matched_ec));
    assert(matched_ec.status == BinauralEcStatus::low_target_energy);

    // Held-out separation condition: target and masker have distinct known
    // interaural delays. The temporal descriptor must recover the +8-sample
    // separation; EC may retain the target after fitting the masker, but its
    // release remains a bounded model candidate, not a perceptual BMLD.
    delay(target_left, target_right, 5);
    auto separated_scene = make_scene(
        target_left, target_right, masker_left, masker_right);

    BinauralBetterEarResult better{};
    assert(estimate_binaural_better_ear(
        separated_scene, ec_config.better_ear, better));
    assert(better.status == BinauralBetterEarStatus::valid);

    BinauralTemporalContrastResult separated_contrast{};
    assert(estimate_binaural_temporal_contrast(
        separated_scene, contrast_config, separated_contrast));
    assert(separated_contrast.status == BinauralTemporalContrastStatus::valid);
    assert(separated_contrast.target.lag_samples == 5);
    assert(separated_contrast.masker.lag_samples == -3);
    assert(std::fabs(
        separated_contrast.signed_lag_separation_samples - 8.0) < 0.05);

    BinauralEcResult separated_ec{};
    assert(estimate_binaural_ec(separated_scene, ec_config, separated_ec));
    assert(separated_ec.status == BinauralEcStatus::valid);
    assert(separated_ec.equalization_delay_samples == -3);
    assert(separated_ec.target_residual_mean_square > 0.01);
    assert(separated_ec.masker_residual_mean_square < 1.0e-8);
    assert(separated_ec.release_db > 0.0);
    assert(std::fabs(separated_ec.better_ear_snr_db -
                     better.better_ear_snr_db) < 1.0e-9);

    // Swap both ears: signed temporal separation reverses, while unsigned
    // separation and the symmetric EC candidate remain invariant.
    for (std::size_t i = 0; i < kN; ++i) {
        swap_target_left[i] = target_right[i];
        swap_masker_left[i] = masker_right[i];
    }
    auto swapped_scene = make_scene(
        swap_target_left, target_left, swap_masker_left, masker_left);

    BinauralTemporalContrastResult swapped_contrast{};
    assert(estimate_binaural_temporal_contrast(
        swapped_scene, contrast_config, swapped_contrast));
    assert(swapped_contrast.target.lag_samples == -5);
    assert(swapped_contrast.masker.lag_samples == 3);
    assert(std::fabs(
        swapped_contrast.signed_lag_separation_samples + 8.0) < 0.05);
    assert(std::fabs(
        swapped_contrast.absolute_lag_separation_samples -
        separated_contrast.absolute_lag_separation_samples) < 0.05);

    BinauralEcResult swapped_ec{};
    assert(estimate_binaural_ec(swapped_scene, ec_config, swapped_ec));
    assert(swapped_ec.status == BinauralEcStatus::valid);
    assert(std::fabs(swapped_ec.release_db - separated_ec.release_db) < 1.0e-5);
    assert(std::fabs(swapped_ec.target_residual_mean_square -
                     separated_ec.target_residual_mean_square) < 1.0e-6);
    assert(std::fabs(swapped_ec.masker_residual_mean_square -
                     separated_ec.masker_residual_mean_square) < 1.0e-8);

    return 0;
}
