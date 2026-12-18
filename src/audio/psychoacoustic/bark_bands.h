#ifndef DSP_PSYCHOACOUSTIC_BARK_BANDS_H
#define DSP_PSYCHOACOUSTIC_BARK_BANDS_H

#include <array>
#include <cstdint>

namespace dsp::psychoacoustic {

constexpr std::size_t kBarkBandCount = 24;

struct BarkBand {
    double lower_hz = 0.0;
    double upper_hz = 0.0;
    double usable_upper_hz = 0.0;
    bool supported_below_nyquist = false;
};

struct BarkBandMap {
    std::array<BarkBand, kBarkBandCount> bands{};
    std::uint32_t valid_mask = 0;
    double sample_rate_hz = 0.0;
    double nyquist_hz = 0.0;
};

// Zwicker approximation. Invalid (negative or non-finite) input returns NaN.
double hz_to_bark(double frequency_hz) noexcept;

// Deterministic inverse by bounded bisection for Bark coordinates [0, 24].
// Invalid/out-of-range input returns NaN.
double bark_to_hz(double bark) noexcept;

// Builds nominal one-Bark bands [i, i+1). A bit is set when that band has
// non-zero frequency support below Nyquist. Partial bands remain marked valid;
// consumers must use usable_upper_hz and the mask rather than assume full bands.
bool make_bark_band_map(double sample_rate_hz, BarkBandMap& output) noexcept;

} // namespace dsp::psychoacoustic

#endif
