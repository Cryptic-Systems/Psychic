#include "psychoacoustic_harmonicity.h"

#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <limits>
#include <vector>

using namespace dsp::psychoacoustic::research;

namespace {
constexpr double kRate = 48000.0;
constexpr std::size_t kFft = 16384u;
constexpr std::size_t kBins = kFft / 2u + 1u;
constexpr double kDf = kRate / static_cast<double>(kFft);

void add_peak(std::vector<double>& psd, double frequency_hz, double power) {
    const auto bin = static_cast<std::size_t>(std::llround(frequency_hz / kDf));
    assert(bin > 0u && bin + 1u < psd.size());
    psd[bin] = power;
}
}

int main() {
    HarmonicityConfig config{};
    config.minimum_fundamental_hz = 80.0;
    config.maximum_fundamental_hz = 1000.0;
    config.maximum_harmonics = 12u;
    config.peak_tolerance_bins = 1u;
    HarmonicityEstimate estimate{};
    std::vector<double> psd(kBins, 0.0);
    HarmonicityPsdView view{psd.data(), psd.size(), kFft, kRate};

    // Matched peak energy in an integer harmonic series.
    add_peak(psd, 220.0, 10.0);
    add_peak(psd, 440.0, 8.0);
    add_peak(psd, 660.0, 6.0);
    add_peak(psd, 880.0, 4.0);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::valid);
    assert(std::abs(estimate.candidate_fundamental_hz - 220.0) <= kDf);
    assert(estimate.matched_harmonic_count == 4u);
    assert(estimate.harmonic_peak_power_fraction > 0.99);

    // Missing fundamental: infer a plausible subharmonic from partials 2..5.
    std::fill(psd.begin(), psd.end(), 0.0);
    add_peak(psd, 440.0, 10.0);
    add_peak(psd, 660.0, 8.0);
    add_peak(psd, 880.0, 6.0);
    add_peak(psd, 1100.0, 4.0);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::valid);
    assert(std::abs(estimate.candidate_fundamental_hz - 220.0) <= kDf);
    assert(estimate.matched_harmonic_count == 4u);
    assert(estimate.maximum_harmonic_index >= 5u);

    // Off-bin fundamental: quantized peak locations remain within a declared
    // one-bin tolerance for this resolution and harmonic range.
    std::fill(psd.begin(), psd.end(), 0.0);
    constexpr double off_bin_f0 = 223.4;
    add_peak(psd, off_bin_f0, 10.0);
    add_peak(psd, 2.0 * off_bin_f0, 8.0);
    add_peak(psd, 3.0 * off_bin_f0, 6.0);
    add_peak(psd, 4.0 * off_bin_f0, 4.0);
    add_peak(psd, 5.0 * off_bin_f0, 2.0);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::valid);
    assert(std::abs(estimate.candidate_fundamental_hz - off_bin_f0) <=
           1.5 * kDf);

    // A flat broadband pedestal does not create local maxima or erase the
    // strong harmonic peaks. A separate weak spurious peak reduces coverage.
    std::fill(psd.begin(), psd.end(), 1.0e-6);
    add_peak(psd, 220.0, 10.0);
    add_peak(psd, 440.0, 8.0);
    add_peak(psd, 660.0, 6.0);
    add_peak(psd, 880.0, 4.0);
    add_peak(psd, 1013.0, 0.2);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::valid);
    assert(std::abs(estimate.candidate_fundamental_hz - 220.0) <= kDf);
    assert(estimate.harmonic_peak_power_fraction > 0.7);
    assert(estimate.harmonic_peak_power_fraction < 1.0);

    // An inharmonic set with the same number of peaks and similar total peak
    // energy must not be reported as an equally complete harmonic series.
    std::fill(psd.begin(), psd.end(), 0.0);
    add_peak(psd, 220.0, 10.0);
    add_peak(psd, 397.0, 8.0);
    add_peak(psd, 613.0, 6.0);
    add_peak(psd, 887.0, 4.0);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::insufficient_harmonics ||
           estimate.harmonic_peak_power_fraction < 0.8);

    // A lone sinusoidal peak is peak-like but cannot establish a fundamental.
    std::fill(psd.begin(), psd.end(), 0.0);
    add_peak(psd, 440.0, 10.0);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::insufficient_peaks);

    // Two peaks with no plausible integer relationship abstain.
    std::fill(psd.begin(), psd.end(), 0.0);
    add_peak(psd, 311.0, 10.0);
    add_peak(psd, 719.0, 9.0);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::insufficient_harmonics);

    // Silence and malformed input are explicit.
    std::fill(psd.begin(), psd.end(), 0.0);
    assert(estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::silence_or_below_floor);
    psd[100] = std::numeric_limits<double>::infinity();
    assert(!estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::invalid_input);

    config.maximum_harmonics = 65u;
    psd[100] = 0.0;
    assert(!estimate_spectral_harmonicity(view, config, estimate));
    assert(estimate.status == HarmonicityStatus::invalid_input);
    return 0;
}
