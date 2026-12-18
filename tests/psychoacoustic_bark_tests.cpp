#include "audio/psychoacoustic/bark_bands.h"

#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>

using dsp::psychoacoustic::BarkBandMap;
using dsp::psychoacoustic::BarkBandPower;
using dsp::psychoacoustic::aggregate_bark_band_power;
using dsp::psychoacoustic::bark_to_hz;
using dsp::psychoacoustic::hz_to_bark;
using dsp::psychoacoustic::kBarkBandCount;
using dsp::psychoacoustic::make_bark_band_map;

namespace {
bool near(double a, double b, double tolerance) {
    return std::abs(a - b) <= tolerance;
}

double total(const BarkBandPower& result) {
    double sum = result.unmapped_power;
    for (double value : result.power) sum += value;
    return sum;
}
}

int main() {
    assert(near(hz_to_bark(0.0), 0.0, 1e-12));
    assert(std::isnan(hz_to_bark(-1.0)));
    assert(std::isnan(hz_to_bark(std::numeric_limits<double>::infinity())));
    assert(std::isnan(bark_to_hz(-0.1)));
    assert(std::isnan(bark_to_hz(24.1)));
    assert(near(bark_to_hz(0.0), 0.0, 1e-12));

    double previous = 0.0;
    for (int i = 0; i <= 24; ++i) {
        const double frequency = bark_to_hz(static_cast<double>(i));
        assert(std::isfinite(frequency));
        assert(frequency >= previous);
        assert(near(hz_to_bark(frequency), static_cast<double>(i), 1e-9));
        previous = frequency;
    }

    previous = hz_to_bark(0.0);
    for (int i = 0; i <= 1000; ++i) {
        const double frequency = 24000.0 * static_cast<double>(i) / 1000.0;
        const double bark = hz_to_bark(frequency);
        assert(std::isfinite(bark));
        assert(bark >= previous);
        previous = bark;
    }

    BarkBandMap full_map;
    assert(make_bark_band_map(48000.0, full_map));
    assert(full_map.sample_rate_hz == 48000.0);
    assert(full_map.nyquist_hz == 24000.0);
    assert(full_map.bands.size() == kBarkBandCount);
    assert(full_map.valid_mask != 0u);
    assert((full_map.valid_mask & (std::uint32_t{1} << 23)) != 0u);

    for (std::size_t i = 0; i < kBarkBandCount; ++i) {
        const auto& band = full_map.bands[i];
        assert(band.lower_hz < band.upper_hz);
        assert(band.usable_upper_hz <= full_map.nyquist_hz);
        if (i > 0) {
            assert(near(band.lower_hz, full_map.bands[i - 1].upper_hz, 1e-8));
        }
    }

    BarkBandMap limited_map;
    assert(make_bark_band_map(8000.0, limited_map));
    assert(limited_map.valid_mask != 0u);
    assert(limited_map.valid_mask != 0x00FFFFFFu);
    for (std::size_t i = 0; i < kBarkBandCount; ++i) {
        if (!limited_map.bands[i].supported_below_nyquist) {
            assert((limited_map.valid_mask & (std::uint32_t{1} << i)) == 0u);
        }
    }

    // Constant spectrum density should conserve the sum of all one-sided
    // bin powers, including energy above the 24-Bark reporting range.
    constexpr std::size_t fft_size = 2048;
    constexpr std::size_t bins = fft_size / 2 + 1;
    double spectrum[bins]{};
    double input_sum = 0.0;
    for (std::size_t i = 0; i < bins; ++i) {
        spectrum[i] = 0.001 * static_cast<double>(i + 1);
        input_sum += spectrum[i];
    }
    BarkBandPower aggregate;
    assert(aggregate_bark_band_power(spectrum, bins, fft_size, 48000.0,
                                     full_map, aggregate));
    assert(near(total(aggregate), input_sum, 1e-9));
    assert(aggregate.valid_mask == full_map.valid_mask);
    assert(aggregate.unmapped_power > 0.0);

    // A single interior bin is divided fractionally at a band boundary;
    // the total remains exactly the input bin power.
    double impulse_bin[bins]{};
    const std::size_t boundary_bin = static_cast<std::size_t>(
        std::floor(bark_to_hz(8.0) / (48000.0 / fft_size) + 0.5));
    impulse_bin[boundary_bin] = 1.0;
    BarkBandPower boundary_result;
    assert(aggregate_bark_band_power(impulse_bin, bins, fft_size, 48000.0,
                                     full_map, boundary_result));
    assert(near(total(boundary_result), 1.0, 1e-12));
    std::size_t nonzero_bands = 0;
    for (double value : boundary_result.power) {
        if (value > 0.0) ++nonzero_bands;
    }
    assert(nonzero_bands >= 2u);
    assert(boundary_result.power[7] > 0.0);
    assert(boundary_result.power[8] > 0.0);

    // Nyquist endpoint and partial-band handling at a lower sample rate.
    double nyquist_only[bins]{};
    nyquist_only[bins - 1] = 0.75;
    BarkBandPower nyquist_result;
    assert(aggregate_bark_band_power(nyquist_only, bins, fft_size, 8000.0,
                                     limited_map, nyquist_result));
    assert(near(total(nyquist_result), 0.75, 1e-12));

    // Silence is deterministic and remains zero.
    double silence[bins]{};
    BarkBandPower silent_result;
    assert(aggregate_bark_band_power(silence, bins, fft_size, 48000.0,
                                     full_map, silent_result));
    assert(total(silent_result) == 0.0);

    // Reject malformed dimensions, stale maps, and invalid spectral values.
    assert(!aggregate_bark_band_power(spectrum, bins - 1, fft_size, 48000.0,
                                      full_map, aggregate));
    assert(total(aggregate) == 0.0);
    assert(!aggregate_bark_band_power(spectrum, bins, fft_size, 44100.0,
                                      full_map, aggregate));
    spectrum[7] = -1.0;
    assert(!aggregate_bark_band_power(spectrum, bins, fft_size, 48000.0,
                                      full_map, aggregate));
    assert(total(aggregate) == 0.0);

    BarkBandMap invalid_map;
    assert(!make_bark_band_map(0.0, invalid_map));
    assert(invalid_map.valid_mask == 0u);
    assert(!make_bark_band_map(std::numeric_limits<double>::quiet_NaN(), invalid_map));
    assert(invalid_map.valid_mask == 0u);

    return 0;
}
