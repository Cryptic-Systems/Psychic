#include "kiss_fft_test_allocator.h"
#include "kiss_fftr.h"
#include "psychoacoustic_harmonicity.h"

#ifdef NDEBUG
#undef NDEBUG
#endif
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr double kPi = 3.141592653589793238462643383279502884;
constexpr double kSampleRate = 48000.0;
constexpr double kFundamentalHz = 223.4;
constexpr std::size_t kFftSize = 16384u;
constexpr double kAmplitudes[] = {0.8, 0.45, 0.28, 0.18, 0.12, 0.08};

std::vector<double> calculate_psd(double active_fraction, double onset_fraction,
                                  double decay_fraction) {
    std::vector<double> samples(kFftSize, 0.0);
    const std::size_t active = static_cast<std::size_t>(
        static_cast<double>(kFftSize) * active_fraction);
    const std::size_t onset = static_cast<std::size_t>(
        static_cast<double>(kFftSize - active) * onset_fraction);
    const std::size_t end = onset + active;
    const double decay_samples = decay_fraction > 0.0
        ? std::max(1.0, decay_fraction * static_cast<double>(active)) : 0.0;

    for (std::size_t i = onset; i < end; ++i) {
        double envelope = 1.0;
        if (decay_samples > 0.0) {
            envelope = std::exp(-static_cast<double>(i - onset) / decay_samples);
        }
        const double time = static_cast<double>(i) / kSampleRate;
        for (std::size_t h = 1; h <= 6; ++h) {
            samples[i] += envelope * kAmplitudes[h - 1] *
                std::sin(2.0 * kPi * kFundamentalHz *
                         static_cast<double>(h) * time + 0.13 * h);
        }
    }

    // Fixed full-frame Hann analysis window. Burst duration/onset/decay are
    // varied independently of the FFT geometry.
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

void run_case(double active_fraction, double onset_fraction, double decay_fraction) {
    const std::vector<double> psd =
        calculate_psd(active_fraction, onset_fraction, decay_fraction);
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
        ? std::abs(estimate.candidate_fundamental_hz - kFundamentalHz) : -1.0;
    std::printf("transient_sweep active=%.3f onset=%.3f decay=%.3f "
                "status=%u f0_hz=%.6f error_hz=%.6f matched=%u peaks=%u score=%.9f\n",
                active_fraction, onset_fraction, decay_fraction,
                static_cast<unsigned int>(estimate.status),
                estimate.candidate_fundamental_hz, error_hz,
                static_cast<unsigned int>(estimate.matched_harmonic_count),
                static_cast<unsigned int>(estimate.detected_peak_count),
                estimate.harmonic_peak_power_fraction);

    if (active_fraction == 1.0 && decay_fraction == 0.0) {
        assert(estimate.status == HarmonicityStatus::valid);
        assert(estimate.matched_harmonic_count >= config.minimum_matched_harmonics);
        assert(error_hz <= 2.0 * (kSampleRate / static_cast<double>(kFftSize)));
    }
    // All sweep points are characterization cases: either a valid finite
    // candidate or an explicit abstention is acceptable. No transient
    // duration is declared a universal perceptual/estimator boundary here.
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
    // Steady control, then shorter bursts at beginning, middle, and end of
    // the fixed frame. Fractions are frame occupancy, not psychoacoustic limits.
    run_case(1.0, 0.0, 0.0);
    for (double duration : {0.125, 0.25, 0.5}) {
        for (double onset : {0.0, 0.5, 1.0}) {
            run_case(duration, onset, 0.0);
        }
    }
    // Exponential amplitude decay is a deliberately simple envelope stressor.
    for (double decay : {0.05, 0.15, 0.35, 0.75}) {
        run_case(0.5, 0.0, decay);
    }
    return 0;
}
