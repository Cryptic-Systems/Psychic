#include "psychoacoustic_tonality_features.h"

#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <limits>
#include <vector>

using namespace dsp::psychoacoustic;
using namespace dsp::psychoacoustic::research;

namespace {
constexpr double kRate = 48000.0;
constexpr std::size_t kFft = 8192u;
constexpr std::size_t kBins = kFft / 2u + 1u;

bool near(double a, double b, double tolerance = 1.0e-9) {
    return std::abs(a - b) <= tolerance;
}

std::size_t first_supported_band(const BarkBandMap& map) {
    for (std::size_t i = 0; i < kBarkBandCount; ++i)
        if (map.bands[i].supported_below_nyquist) return i;
    return kBarkBandCount;
}
}

int main() {
    BarkBandMap map{};
    assert(make_bark_band_map(kRate, map));
    const std::size_t band = first_supported_band(map);
    assert(band < kBarkBandCount);

    std::vector<double> flat(kBins, 0.0);
    const double df = kRate / static_cast<double>(kFft);
    std::size_t first = kBins, last = 0u;
    for (std::size_t bin = 1; bin < kBins; ++bin) {
        const double hz = static_cast<double>(bin) * df;
        if (hz >= map.bands[band].lower_hz &&
            hz < map.bands[band].usable_upper_hz) {
            flat[bin] = 2.0e-9;
            first = std::min(first, bin);
            last = bin;
        }
    }
    assert(last - first + 1u >= 4u);

    TonalityPsdView view{flat.data(), flat.size(), kFft, kRate};
    TonalityFeatureFrame result{};
    TonalityFeatureConfig config{};
    assert(extract_bark_tonality_features(view, map, config, result));
    const auto flat_feature = result.bands[band];
    assert(flat_feature.status == TonalityFeatureStatus::valid);
    assert(near(flat_feature.partial_spectral_flatness, 1.0));
    assert(near(flat_feature.peak_prominence_db, 0.0));
    assert(near(flat_feature.peak_energy_concentration,
                1.0 / static_cast<double>(flat_feature.valid_bin_count)));
    assert((result.valid_mask & (std::uint32_t{1} << band)) != 0u);

    // A single elevated spectral bin must lower SFM and increase peak evidence.
    const std::size_t peak = first + (last - first) / 2u;
    flat[peak] = 2.0e-6;
    assert(extract_bark_tonality_features(view, map, config, result));
    const auto& tonal_feature = result.bands[band];
    assert(tonal_feature.status == TonalityFeatureStatus::valid);
    assert(tonal_feature.partial_spectral_flatness < 1.0);
    assert(tonal_feature.peak_prominence_db > 10.0);
    assert(tonal_feature.peak_energy_concentration >
           flat_feature.peak_energy_concentration);
    assert(near(tonal_feature.peak_frequency_hz,
                static_cast<double>(peak) * df));

    // Uniform gain preserves normalized descriptors away from the floor.
    for (double& value : flat) value *= 100.0;
    TonalityFeatureFrame scaled{};
    assert(extract_bark_tonality_features(view, map, config, scaled));
    assert(near(scaled.bands[band].partial_spectral_flatness,
                tonal_feature.partial_spectral_flatness, 1.0e-8));
    assert(near(scaled.bands[band].peak_prominence_db,
                tonal_feature.peak_prominence_db, 1.0e-8));
    assert(near(scaled.bands[band].peak_energy_concentration,
                tonal_feature.peak_energy_concentration, 1.0e-8));

    // Peak neighbourhoods must not leak across Bark-band boundaries.
    std::fill(flat.begin(), flat.end(), 0.0);
    for (std::size_t bin = first; bin <= last; ++bin) flat[bin] = 2.0e-9;
    flat[first - 1u] = 2.0e-6; // Strong adjacent-band bin must be excluded.
    flat[first] = 2.0e-6;      // Put the peak on this band's lower edge.
    assert(extract_bark_tonality_features(view, map, config, result));
    assert(result.bands[band].status == TonalityFeatureStatus::valid);
    assert(near(result.bands[band].peak_frequency_hz,
                static_cast<double>(first) * df));
    assert(result.bands[band].peak_prominence_db > 20.0);

    // Silence is explicitly unavailable, not maximally tonal.
    std::fill(flat.begin(), flat.end(), 0.0);
    assert(extract_bark_tonality_features(view, map, config, result));
    assert(result.bands[band].status ==
           TonalityFeatureStatus::silence_or_below_floor);
    assert((result.valid_mask & (std::uint32_t{1} << band)) == 0u);

    // Too few bins abstains instead of manufacturing a descriptor.
    config.minimum_bins = 10000u;
    assert(extract_bark_tonality_features(view, map, config, result));
    assert(result.bands[band].status == TonalityFeatureStatus::insufficient_bins);
    config.minimum_bins = 4u;

    // Invalid PSD fails closed and resets the entire output.
    flat[first] = std::numeric_limits<double>::quiet_NaN();
    result.valid_mask = 0xffffffffu;
    assert(!extract_bark_tonality_features(view, map, config, result));
    assert(result.valid_mask == 0u);
    for (const auto& feature : result.bands)
        assert(feature.status == TonalityFeatureStatus::not_observable);

    // Invalid map identity and invalid estimator floor are rejected.
    flat[first] = 0.0;
    BarkBandMap wrong_map = map;
    wrong_map.sample_rate_hz = 44100.0;
    assert(!extract_bark_tonality_features(view, wrong_map, config, result));
    BarkBandMap malformed_map = map;
    malformed_map.bands[band].lower_hz += 1.0;
    assert(!extract_bark_tonality_features(view, malformed_map, config, result));
    config.psd_floor = 0.0;
    assert(!extract_bark_tonality_features(view, map, config, result));

    // Finite inputs can still overflow aggregate arithmetic. The extractor
    // must fail closed and reset all partial results rather than emit Inf/NaN.
    config.psd_floor = 1.0e-24;
    std::fill(flat.begin(), flat.end(), 0.0);
    for (std::size_t bin = first; bin <= last; ++bin)
        flat[bin] = std::numeric_limits<double>::max();
    result.valid_mask = 0xffffffffu;
    assert(!extract_bark_tonality_features(view, map, config, result));
    assert(result.valid_mask == 0u);
    for (const auto& feature : result.bands)
        assert(feature.status == TonalityFeatureStatus::not_observable);
    return 0;
}
