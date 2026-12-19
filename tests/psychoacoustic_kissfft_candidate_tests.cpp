#include "kiss_fft_test_allocator.h"
#include "kiss_fftr.h"

#include <algorithm>
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include <cmath>
#include <complex>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <initializer_list>
#include <vector>

namespace {
constexpr double kPi = 3.141592653589793238462643383279502884;
std::size_t g_fft_allocator_calls = 0;

std::vector<std::complex<double>> reference_dft(const std::vector<double>& input) {
    const std::size_t n = input.size();
    std::vector<std::complex<double>> result(n / 2 + 1);
    for (std::size_t k = 0; k <= n / 2; ++k) {
        std::complex<double> sum(0.0, 0.0);
        for (std::size_t i = 0; i < n; ++i) {
            const double phase = -2.0 * kPi * static_cast<double>(k * i)
                               / static_cast<double>(n);
            sum += input[i] * std::complex<double>(std::cos(phase), std::sin(phase));
        }
        result[k] = sum;
    }
    return result;
}

double mean_square(const std::vector<double>& input) {
    double total = 0.0;
    for (double sample : input) total += sample * sample;
    return total / static_cast<double>(input.size());
}

void check_transform(kiss_fftr_cfg plan,
                     const std::vector<double>& input,
                     std::vector<kiss_fft_cpx>& bins,
                     bool compare_reference) {
    g_fft_allocator_calls = 0;
    kiss_fftr(plan, input.data(), bins.data());
    // Custom KISSFFT allocator hooks make any transform-time allocation visible.
    assert(g_fft_allocator_calls == 0);

    const std::size_t n = input.size();
    double integrated_power = 0.0;
    std::vector<std::complex<double>> reference;
    if (compare_reference) reference = reference_dft(input);

    for (std::size_t k = 0; k < bins.size(); ++k) {
        const double re = bins[k].r;
        const double im = bins[k].i;
        assert(std::isfinite(re) && std::isfinite(im));
        const double raw_power = re * re + im * im;
        const double weight = (k == 0 || k == n / 2) ? 1.0 : 2.0;
        integrated_power += weight * raw_power / (static_cast<double>(n) * n);

        if (compare_reference) {
            const double error = std::abs(std::complex<double>(re, im) - reference[k]);
            assert(error <= 1e-9 * (1.0 + std::abs(reference[k])));
        }
    }
    assert(std::abs(integrated_power - mean_square(input)) <= 2e-10);
}

void run_size(std::size_t n) {
    assert(n >= 64 && n <= 4096 && (n % 2) == 0);
    std::size_t plan_bytes = 0;
    assert(kiss_fftr_alloc(static_cast<int>(n), 0, nullptr, &plan_bytes) == nullptr);
    assert(plan_bytes > 0);

    std::vector<std::max_align_t> plan_storage(
        (plan_bytes + sizeof(std::max_align_t) - 1) / sizeof(std::max_align_t));
    std::size_t supplied_bytes = plan_bytes;
    kiss_fftr_cfg plan = kiss_fftr_alloc(
        static_cast<int>(n), 0, plan_storage.data(), &supplied_bytes);
    assert(plan != nullptr && supplied_bytes == plan_bytes);
    assert(g_fft_allocator_calls == 0);

    std::vector<kiss_fft_cpx> bins(n / 2 + 1);

    std::vector<double> input(n, 0.0);
    input[0] = 1.0;
    check_transform(plan, input, bins, n <= 256);

    std::fill(input.begin(), input.end(), 0.0);
    check_transform(plan, input, bins, n <= 256);
    for (const auto& bin : bins) assert(bin.r == 0.0 && bin.i == 0.0);

    std::fill(input.begin(), input.end(), 0.25);
    check_transform(plan, input, bins, n <= 256);
    assert(std::abs(bins[0].r / static_cast<double>(n) - 0.25) < 1e-12);

    std::fill(input.begin(), input.end(), 0.0);
    const std::size_t tone_bin = 7;
    for (std::size_t i = 0; i < n; ++i)
        input[i] = 0.5 * std::sin(2.0 * kPi * tone_bin * i / n);
    check_transform(plan, input, bins, n <= 256);
    assert(std::abs((bins[tone_bin].r * bins[tone_bin].r
                   + bins[tone_bin].i * bins[tone_bin].i) / (n * n) - 0.0625) < 1e-10);

    for (std::size_t i = 0; i < n; ++i)
        input[i] = 0.4 * std::sin(2.0 * kPi * (tone_bin + 0.37) * i / n + 0.2);
    check_transform(plan, input, bins, n <= 256);

    for (std::size_t i = 0; i < n; ++i)
        input[i] = (i % 2 == 0) ? 0.5 : -0.5;
    check_transform(plan, input, bins, n <= 256);
    assert(std::abs(bins[n / 2].r / static_cast<double>(n) - 0.5) < 1e-12);

    std::uint32_t state = 0xC0FFEEu;
    for (double& sample : input) {
        state = state * 1664525u + 1013904223u;
        sample = (static_cast<double>(state) / 4294967295.0 * 2.0 - 1.0) * 0.7;
    }
    check_transform(plan, input, bins, n <= 256);
}
} // namespace

extern "C" void* psycho_fft_test_alloc(size_t bytes) {
    ++g_fft_allocator_calls;
    return std::malloc(bytes);
}

extern "C" void psycho_fft_test_free(void* pointer) {
    std::free(pointer);
}

int main() {
    for (std::size_t n : {64u, 128u, 256u, 512u, 1024u, 2048u, 4096u})
        run_size(n);
    return 0;
}
