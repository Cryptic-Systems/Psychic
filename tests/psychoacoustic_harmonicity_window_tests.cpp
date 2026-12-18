#include "kiss_fft_test_allocator.h"
#include "kiss_fftr.h"
#include "psychoacoustic_harmonicity.h"

#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdlib>
#include <vector>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr double kPi = 3.141592653589793238462643383279502884;
constexpr double kSampleRate = 48000.0;
constexpr double kFundamentalHz = 223.4;

enum class WindowKind { rectangular, hann };

std::vector<double> make_signal(std::size_t size) {
    std::vector<double> samples(size, 0.0);
    constexpr double amplitudes[] = {0.8, 0.45, 0.28, 0.18, 0.12};
    for (std::size_t i = 0; i < size; ++i) {
        const double phase_time = static_cast<double>(i) / kSampleRate;
        for (std::size_t h = 1; h <= 5; ++h) {
            samples[i] += amplitudes[h - 1] *
                std::sin(2.0 * kPi * kFundamentalHz *
                         static_cast<double>(h) * phase_time + 0.13 * h);
        }
    }
    return samples;
}

void apply_window(std::vector<double>& samples, WindowKind kind) {
    if (kind == WindowKind::rectangular) return;
    const double denominator = static_cast<double>(samples.size() - 1u);
    for (std::size_t i = 0; i < samples.size(); ++i) {
        const double phase = 2.0 * kPi * static_cast<double>(i) / denominator;
        const double window = 0.5 - 0.5 * std::cos(phase);
        samples[i] *= window;
    }
}

std::vector<double> calculate_psd(std::size_t size, WindowKind window_kind) {
    std::vector<double> samples = make_signal(size);
    apply_window(samples, window_kind);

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

    // One-sided power-per-Hz scale. A common positive scale factor does not
    // change this estimator's peak ordering or harmonic match geometry.
    const double bin_width = kSampleRate / static_cast<double>(size);
    std::vector<double> psd(bins.size(), 0.0);
    for (std::size_t k = 0; k < bins.size(); ++k) {
        const double re = bins[k].r;
        const double im = bins[k].i;
        const double one_sided = (k == 0u || k == size / 2u) ? 1.0 : 2.0;
        psd[k] = one_sided * (re * re + im * im) / (bin_width * size * size);
    }
    return psd;
}

void run_case(std::size_t size, WindowKind window_kind) {
    const std::vector<double> psd = calculate_psd(size, window_kind);
    HarmonicityConfig config{};
    config.minimum_fundamental_hz = 100.0;
    config.maximum_fundamental_hz = 500.0;
    config.maximum_harmonics = 12u;
    // Hann main lobes are wider than an ideal quantized peak; two bins is
    // explicitly declared for both windows to keep the comparison symmetric.
    config.peak_tolerance_bins = 2u;
    config.minimum_matched_harmonics = 4u;

    HarmonicityEstimate estimate{};
    const HarmonicityPsdView view{
        psd.data(), psd.size(), size, kSampleRate};
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::valid);
    assert(estimate.matched_harmonic_count >= 4u);
    const double bin_width = kSampleRate / static_cast<double>(size);
    assert(std::abs(estimate.candidate_fundamental_hz - kFundamentalHz) <=
           2.0 * bin_width);
}
} // namespace

extern "C" void* psycho_fft_test_alloc(size_t bytes) {
    return std::malloc(bytes);
}

extern "C" void psycho_fft_test_free(void* pointer) {
    std::free(pointer);
}

int main() {
    for (std::size_t size : {2048u, 4096u, 8192u, 16384u}) {
        run_case(size, WindowKind::rectangular);
        run_case(size, WindowKind::hann);
    }
    return 0;
}
