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
constexpr std::uint32_t kInitialSeed = 0x6d2b79f5u;

std::uint32_t next_random(std::uint32_t& state) {
    // xorshift32: deterministic, compact, and independent of stdlib RNGs.
    state ^= state << 13u;
    state ^= state >> 17u;
    state ^= state << 5u;
    return state;
}

double uniform_signed(std::uint32_t& state) {
    const double unit = static_cast<double>(next_random(state)) /
                        static_cast<double>(UINT32_MAX);
    return 2.0 * unit - 1.0;
}

std::vector<double> make_noisy_signal(std::size_t size, double snr_db) {
    std::vector<double> samples(size, 0.0);
    constexpr double amplitudes[] = {0.8, 0.45, 0.28, 0.18, 0.12};
    double signal_square_sum = 0.0;
    for (std::size_t i = 0; i < size; ++i) {
        const double time = static_cast<double>(i) / kSampleRate;
        for (std::size_t h = 1; h <= 5; ++h) {
            samples[i] += amplitudes[h - 1] *
                std::sin(2.0 * kPi * kFundamentalHz *
                         static_cast<double>(h) * time + 0.13 * h);
        }
        signal_square_sum += samples[i] * samples[i];
    }
    const double signal_rms = std::sqrt(signal_square_sum /
                                        static_cast<double>(size));
    const double noise_rms = signal_rms * std::pow(10.0, -snr_db / 20.0);
    // Sum twelve independent uniforms to form a deterministic,
    // approximately Gaussian, zero-mean noise sequence.
    std::uint32_t state = kInitialSeed;
    for (double& sample : samples) {
        double noise = 0.0;
        for (unsigned int i = 0; i < 12u; ++i)
            noise += uniform_signed(state);
        noise /= 2.0; // Sum of 12 U[-1,1] values has standard deviation 2.
        sample += noise * noise_rms;
    }
    return samples;
}

std::vector<double> calculate_psd(std::size_t size, double snr_db) {
    std::vector<double> samples = make_noisy_signal(size, snr_db);
    const double denominator = static_cast<double>(size - 1u);
    for (std::size_t i = 0; i < size; ++i) {
        const double phase = 2.0 * kPi * static_cast<double>(i) / denominator;
        samples[i] *= 0.5 - 0.5 * std::cos(phase);
    }

    std::size_t plan_bytes = 0u;
    assert(kiss_fftr_alloc(static_cast<int>(size), 0, nullptr, &plan_bytes) == nullptr);
    assert(plan_bytes > 0u);
    std::vector<std::max_align_t> plan_storage(
        (plan_bytes + sizeof(std::max_align_t) - 1u) / sizeof(std::max_align_t));
    std::size_t supplied_bytes = plan_bytes;
    kiss_fftr_cfg plan = kiss_fftr_alloc(
        static_cast<int>(size), 0, plan_storage.data(), &supplied_bytes);
    assert(plan != nullptr && supplied_bytes == plan_bytes);

    std::vector<kiss_fft_cpx> bins(size / 2u + 1u);
    kiss_fftr(plan, samples.data(), bins.data());
    const double bin_width = kSampleRate / static_cast<double>(size);
    std::vector<double> psd(bins.size(), 0.0);
    for (std::size_t k = 0; k < bins.size(); ++k) {
        const double re = bins[k].r;
        const double im = bins[k].i;
        const double one_sided = (k == 0u || k == size / 2u) ? 1.0 : 2.0;
        psd[k] = one_sided * (re * re + im * im) /
                 (bin_width * size * size);
    }
    return psd;
}

void run_case(double snr_db) {
    constexpr std::size_t kFftSize = 4096u;
    const std::vector<double> psd = calculate_psd(kFftSize, snr_db);
    HarmonicityConfig config{};
    config.minimum_fundamental_hz = 100.0;
    config.maximum_fundamental_hz = 500.0;
    config.maximum_harmonics = 12u;
    config.peak_tolerance_bins = 2u;
    config.minimum_matched_harmonics = 4u;

    HarmonicityEstimate estimate{};
    const HarmonicityPsdView view{
        psd.data(), psd.size(), kFftSize, kSampleRate};
    assert(estimate_spectral_harmonicity(view, config, estimate));
    const double bin_width = kSampleRate / static_cast<double>(kFftSize);
    const bool valid = estimate.status == HarmonicityStatus::valid;
    const double error_hz = valid
        ? std::abs(estimate.candidate_fundamental_hz - kFundamentalHz)
        : -1.0;
    std::printf("noise_sweep seed=0x%08x snr_db=%.1f status=%u "
                "f0_hz=%.6f f0_error_hz=%.6f matched=%u peaks=%u score=%.9f\n",
                kInitialSeed, snr_db, static_cast<unsigned int>(estimate.status),
                estimate.candidate_fundamental_hz, error_hz,
                static_cast<unsigned int>(estimate.matched_harmonic_count),
                static_cast<unsigned int>(estimate.detected_peak_count),
                estimate.harmonic_peak_power_fraction);

    // The clean/high-SNR control must recover the constructed fundamental.
    // Lower-SNR cases deliberately permit either a valid estimate or abstention:
    // their measurements characterize the boundary rather than presupposing it.
    if (snr_db >= 40.0) {
        assert(valid);
        assert(estimate.matched_harmonic_count >= 4u);
        assert(error_hz <= 2.0 * bin_width);
    }
    if (valid) {
        assert(std::isfinite(estimate.candidate_fundamental_hz));
        assert(std::isfinite(estimate.harmonic_peak_power_fraction));
        assert(estimate.harmonic_peak_power_fraction >= 0.0);
        assert(estimate.harmonic_peak_power_fraction <= 1.0);
    } else {
        assert(estimate.status == HarmonicityStatus::insufficient_peaks ||
               estimate.status == HarmonicityStatus::insufficient_harmonics ||
               estimate.status == HarmonicityStatus::silence_or_below_floor);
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
    // Same seeded noise realization at each level; only noise amplitude changes.
    for (double snr_db : {60.0, 40.0, 30.0, 20.0, 10.0, 0.0})
        run_case(snr_db);
    return 0;
}
