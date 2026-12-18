#include "psychoacoustic_harmonicity.h"

#include <cassert>
#include <cmath>
#include <cstddef>
#include <vector>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr double kSampleRate = 48000.0;
constexpr double kFundamentalHz = 223.4;

struct ResolutionCase {
    std::size_t fft_size;
    double maximum_error_hz;
};

void run_resolution_case(const ResolutionCase& test_case) {
    const double bin_width = kSampleRate / static_cast<double>(test_case.fft_size);
    const std::size_t bin_count = test_case.fft_size / 2u + 1u;
    std::vector<double> psd(bin_count, 0.0);

    // Quantized ideal peak locations isolate FFT-grid sensitivity. These are
    // not windowed time-domain FFTs and make no claim about leakage behaviour.
    constexpr double powers[] = {10.0, 8.0, 6.0, 4.0, 2.0};
    for (std::size_t harmonic = 1u; harmonic <= 5u; ++harmonic) {
        const double frequency = kFundamentalHz * static_cast<double>(harmonic);
        const auto bin = static_cast<std::size_t>(
            std::llround(frequency / bin_width));
        assert(bin > 0u && bin + 1u < bin_count);
        psd[bin] = powers[harmonic - 1u];
    }

    HarmonicityConfig config{};
    config.minimum_fundamental_hz = 80.0;
    config.maximum_fundamental_hz = 1000.0;
    config.maximum_harmonics = 12u;
    config.peak_tolerance_bins = 1u;
    config.minimum_matched_harmonics = 4u;

    HarmonicityEstimate estimate{};
    const HarmonicityPsdView view{
        psd.data(), psd.size(), test_case.fft_size, kSampleRate};
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::valid);
    assert(estimate.matched_harmonic_count == 5u);
    assert(std::abs(estimate.candidate_fundamental_hz - kFundamentalHz) <=
           test_case.maximum_error_hz);
}

} // namespace

int main() {
    // The error budget is stated in Hz and tied to each tested FFT grid.
    // It is intentionally not described as perceptual pitch accuracy.
    constexpr ResolutionCase cases[] = {
        {2048u, 1.0 * (kSampleRate / 2048.0)},
        {4096u, 1.0 * (kSampleRate / 4096.0)},
        {8192u, 1.0 * (kSampleRate / 8192.0)},
        {16384u, 1.0 * (kSampleRate / 16384.0)},
        {32768u, 1.0 * (kSampleRate / 32768.0)},
    };
    for (const auto& test_case : cases)
        run_resolution_case(test_case);
    return 0;
}
