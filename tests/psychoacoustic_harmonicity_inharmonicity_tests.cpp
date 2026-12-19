#include "kiss_fft_test_allocator.h"
#include "kiss_fftr.h"
#include "psychoacoustic_harmonicity.h"

#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr double kPi = 3.141592653589793238462643383279502884;
constexpr double kSampleRate = 48000.0;
constexpr double kFundamentalHz = 223.4;
constexpr std::size_t kFftSize = 8192u;
constexpr double kAmplitudes[] = {0.8, 0.45, 0.28, 0.18, 0.12, 0.08};

std::vector<double> calculate_psd(double inharmonicity) {
    std::vector<double> samples(kFftSize, 0.0);
    const double duration = static_cast<double>(kFftSize) / kSampleRate;
    for (std::size_t i = 0; i < kFftSize; ++i) {
        const double time = static_cast<double>(i) / kSampleRate;
        for (std::size_t h = 1; h <= 6; ++h) {
            // Stiff-string-inspired partial series, normalized so partial 1
            // remains exactly at kFundamentalHz for every sweep value.
            const double n = static_cast<double>(h);
            const double ratio = std::sqrt(
                (1.0 + inharmonicity * n * n) /
                (1.0 + inharmonicity));
            const double frequency = n * kFundamentalHz * ratio;
            samples[i] += kAmplitudes[h - 1] *
                std::sin(2.0 * kPi * frequency * time + 0.13 * h);
        }
    }

    const double denominator = static_cast<double>(kFftSize - 1u);
    for (std::size_t i = 0; i < kFftSize; ++i) {
        const double phase = 2.0 * kPi * static_cast<double>(i) / denominator;
        samples[i] *= 0.5 - 0.5 * std::cos(phase);
    }

    std::size_t plan_bytes = 0u;
    assert(kiss_fftr_alloc(static_cast<int>(kFftSize), 0, nullptr, &plan_bytes) == nullptr);
    assert(plan_bytes > 0u);
    std::vector<std::max_align_t> plan_storage(
        (plan_bytes + sizeof(std::max_align_t) - 1u) / sizeof(std::max_align_t));
    std::size_t supplied_bytes = plan_bytes;
    kiss_fftr_cfg plan = kiss_fftr_alloc(
        static_cast<int>(kFftSize), 0, plan_storage.data(), &supplied_bytes);
    assert(plan != nullptr && supplied_bytes == plan_bytes);

    std::vector<kiss_fft_cpx> bins(kFftSize / 2u + 1u);
    kiss_fftr(plan, samples.data(), bins.data());
    const double bin_width = kSampleRate / static_cast<double>(kFftSize);
    std::vector<double> psd(bins.size(), 0.0);
    for (std::size_t k = 0; k < bins.size(); ++k) {
        const double re = bins[k].r;
        const double im = bins[k].i;
        const double one_sided = (k == 0u || k == kFftSize / 2u) ? 1.0 : 2.0;
        psd[k] = one_sided * (re * re + im * im) /
                 (bin_width * kFftSize * kFftSize);
    }
    return psd;
}

void run_case(double inharmonicity) {
    const std::vector<double> psd = calculate_psd(inharmonicity);
    HarmonicityConfig config{};
    config.minimum_fundamental_hz = 180.0;
    config.maximum_fundamental_hz = 260.0;
    config.maximum_harmonics = 8u;
    config.peak_tolerance_bins = 2u;
    config.minimum_matched_harmonics = 4u;

    HarmonicityEstimate estimate{};
    const HarmonicityPsdView view{
        psd.data(), psd.size(), kFftSize, kSampleRate};
    assert(estimate_spectral_harmonicity(view, config, estimate));
    const double error_hz = estimate.status == HarmonicityStatus::valid
        ? std::abs(estimate.candidate_fundamental_hz - kFundamentalHz)
        : -1.0;
    std::printf("inharmonicity_sweep B=%.6f status=%u f0_hz=%.6f "
                "f0_error_hz=%.6f matched=%u retained_peaks=%u score=%.9f\n",
                inharmonicity, static_cast<unsigned int>(estimate.status),
                estimate.candidate_fundamental_hz, error_hz,
                static_cast<unsigned int>(estimate.matched_harmonic_count),
                static_cast<unsigned int>(estimate.detected_peak_count),
                estimate.harmonic_peak_power_fraction);

    if (inharmonicity == 0.0) {
        assert(estimate.status == HarmonicityStatus::valid);
        assert(estimate.matched_harmonic_count >= 4u);
        assert(error_hz <= 2.0 * (kSampleRate / static_cast<double>(kFftSize)));
    }
    // At this deliberately strong stiffness, the generated partials no longer
    // form a four-partial integer harmonic comb within the declared tolerance.
    // The estimator must abstain instead of presenting a confident f0.
    if (inharmonicity == 0.02) {
        assert(estimate.status == HarmonicityStatus::insufficient_harmonics ||
               estimate.status == HarmonicityStatus::insufficient_peaks);
    }
    if (estimate.status == HarmonicityStatus::valid) {
        assert(std::isfinite(estimate.candidate_fundamental_hz));
        assert(std::isfinite(estimate.harmonic_peak_power_fraction));
        assert(estimate.matched_harmonic_count >= config.minimum_matched_harmonics);
    }
}
} // namespace

extern "C" void* psycho_fft_test_alloc(size_t bytes) {
    return std::malloc(bytes);
}

extern "C" void psycho_fft_test_free(void* pointer) {
    std::free(pointer);
}

int main() {
    for (double value : {0.0, 0.00001, 0.00005, 0.0001,
                         0.00025, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02})
        run_case(value);
    return 0;
}
