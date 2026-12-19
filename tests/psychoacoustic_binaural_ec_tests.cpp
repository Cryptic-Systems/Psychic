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
}

int main() {
    float tl[kN]{}, tr[kN]{}, ml[kN]{}, mr[kN]{};
    BinauralEcConfig cfg{};
    BinauralEcResult out{};

    // Diotic target and masker cancel together: EC must abstain rather than
    // report an artificial release from a near-zero target residual.
    fill(tl, 0.2f); fill(tr, 0.2f);
    fill(ml, 0.2f); fill(mr, 0.2f);
    auto input = make_input(tl, tr, ml, mr);
    assert(!estimate_binaural_ec(input, cfg, out));
    assert(out.status == BinauralEcStatus::low_target_energy);

    // Antiphasic target with a diotic masker: the masker-derived transform
    // cancels masker while retaining target. This is a synthetic control only.
    fill(tl, 0.2f); fill(tr, -0.2f);
    fill(ml, 0.2f); fill(mr, 0.2f);
    assert(estimate_binaural_ec(input, cfg, out));
    assert(out.status == BinauralEcStatus::valid);
    assert(out.masker_residual_mean_square < 1.0e-10);
    assert(out.target_residual_mean_square > 0.1);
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
