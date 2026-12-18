#include "audio/psychoacoustic/bark_bands.h"

#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>

using dsp::psychoacoustic::BarkBandMap;
using dsp::psychoacoustic::bark_to_hz;
using dsp::psychoacoustic::hz_to_bark;
using dsp::psychoacoustic::kBarkBandCount;
using dsp::psychoacoustic::make_bark_band_map;

namespace {
bool near(double a, double b, double tolerance) {
    return std::abs(a - b) <= tolerance;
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

    BarkBandMap invalid_map;
    assert(!make_bark_band_map(0.0, invalid_map));
    assert(invalid_map.valid_mask == 0u);
    assert(!make_bark_band_map(std::numeric_limits<double>::quiet_NaN(), invalid_map));
    assert(invalid_map.valid_mask == 0u);

    return 0;
}
