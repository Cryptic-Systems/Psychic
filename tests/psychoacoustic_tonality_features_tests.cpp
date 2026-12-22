#include "psychoacoustic_tonality_features.h"

#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <complex>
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

void radix2_fft(std::vector<std::complex<double>>& values) {
    const std::size_t n = values.size();
    for (std::size_t i = 1u, j = 0u; i < n; ++i) {
        std::size_t bit = n >> 1u;
        for (; (j & bit) != 0u; bit >>= 1u) j ^= bit;
        j ^= bit;
        if (i < j) std::swap(values[i], values[j]);
    }
    for (std::size_t length = 2u; length <= n; length <<= 1u) {
        const double angle = -2.0 * 3.14159265358979323846 /
                             static_cast<double>(length);
        const std::complex<double> root(std::cos(angle), std::sin(angle));
        for (std::size_t start = 0u; start < n; start += length) {
            std::complex<double> factor(1.0, 0.0);
            for (std::size_t offset = 0u; offset < length / 2u; ++offset) {
                const auto even = values[start + offset];
                const auto odd = values[start + offset + length / 2u] * factor;
                values[start + offset] = even + odd;
                values[start + offset + length / 2u] = even - odd;
                factor *= root;
            }
        }
    }
}

double time_domain_tone_prominence(std::size_t fft_size, double frequency_hz,
                                   bool use_hann) {
    std::vector<std::complex<double>> samples(fft_size);
    double window_energy = 0.0;
    for (std::size_t i = 0u; i < fft_size; ++i) {
        const double phase = 2.0 * 3.14159265358979323846 * frequency_hz *
                             static_cast<double>(i) / kRate;
        const double window = use_hann
            ? 0.5 - 0.5 * std::cos(2.0 * 3.14159265358979323846 *
                                   static_cast<double>(i) /
                                   static_cast<double>(fft_size - 1u))
            : 1.0;
        window_energy += window * window;
        samples[i] = std::complex<double>(window * std::sin(phase), 0.0);
    }
    radix2_fft(samples);
    std::vector<double> psd(fft_size / 2u + 1u, 0.0);
    for (std::size_t bin = 0u; bin < psd.size(); ++bin) {
        const double one_sided = (bin == 0u || bin == fft_size / 2u) ? 1.0 : 2.0;
        psd[bin] = one_sided * std::norm(samples[bin]) /
                   (kRate * window_energy);
    }
    BarkBandMap local_map{};
    assert(make_bark_band_map(kRate, local_map));
    TonalityPsdView local_view{psd.data(), psd.size(), fft_size, kRate};
    TonalityFeatureFrame local_result{};
    TonalityFeatureConfig local_config{};
    assert(extract_bark_tonality_features(
        local_view, local_map, local_config, local_result));
    for (std::size_t i = 0u; i < kBarkBandCount; ++i) {
        if (frequency_hz >= local_map.bands[i].lower_hz &&
            frequency_hz < local_map.bands[i].usable_upper_hz) {
            assert(local_result.bands[i].status == TonalityFeatureStatus::valid);
            return local_result.bands[i].peak_prominence_db;
        }
    }
    assert(false && "tone must be inside a supported Bark band");
    return 0.0;
}



// Count dominant local maxima in a fixed analysis region for a two-tone,
// windowed time-domain signal. This is a resolution characterization oracle,
// not a production peak picker or perceptual model.
std::size_t time_domain_two_tone_peak_count(std::size_t fft_size,
                                           double separation_hz,
                                           bool use_hann) {
    std::vector<std::complex<double>> samples(fft_size);
    for (std::size_t i = 0u; i < fft_size; ++i) {
        const double index = static_cast<double>(i);
        const double window = use_hann
            ? 0.5 - 0.5 * std::cos(2.0 * 3.14159265358979323846 * index /
                                   static_cast<double>(fft_size - 1u))
            : 1.0;
        const double lower_phase = 2.0 * 3.14159265358979323846 *
            (1000.0 - separation_hz * 0.5) * index / kRate;
        const double upper_phase = 2.0 * 3.14159265358979323846 *
            (1000.0 + separation_hz * 0.5) * index / kRate;
        const double sample = window *
            (std::sin(lower_phase) + 0.5 * std::sin(upper_phase));
        samples[i] = std::complex<double>(sample, 0.0);
    }
    radix2_fft(samples);
    std::vector<double> power(fft_size / 2u + 1u, 0.0);
    const double bin_width = kRate / static_cast<double>(fft_size);
    std::size_t first = power.size();
    std::size_t last = 0u;
    double maximum = 0.0;
    for (std::size_t bin = 0u; bin < power.size(); ++bin) {
        const double frequency = static_cast<double>(bin) * bin_width;
        power[bin] = std::norm(samples[bin]);
        if (frequency >= 900.0 && frequency <= 1100.0) {
            first = std::min(first, bin);
            last = bin;
            maximum = std::max(maximum, power[bin]);
        }
    }
    assert(first < last && maximum > 0.0);
    std::size_t peaks = 0u;
    for (std::size_t bin = first + 1u; bin < last; ++bin) {
        if (power[bin] > maximum * 0.05 &&
            power[bin] > power[bin - 1u] &&
            power[bin] >= power[bin + 1u]) {
            ++peaks;
        }
    }
    return peaks;
}

double fixed_hz_peak_prominence(const std::vector<double>& psd,
                                std::size_t fft_size,
                                double sample_rate_hz,
                                std::size_t peak_bin,
                                double half_width_hz) {
    const double bin_width = sample_rate_hz / static_cast<double>(fft_size);
    const double peak_frequency = static_cast<double>(peak_bin) * bin_width;
    double neighbour_sum = 0.0;
    std::size_t neighbour_count = 0u;
    for (std::size_t bin = 1u; bin < psd.size(); ++bin) {
        if (bin == peak_bin) continue;
        const double frequency = static_cast<double>(bin) * bin_width;
        if (std::abs(frequency - peak_frequency) <= half_width_hz) {
            neighbour_sum += psd[bin];
            ++neighbour_count;
        }
    }
    assert(neighbour_count > 0u);
    return 10.0 * std::log10(psd[peak_bin] /
                             (neighbour_sum / static_cast<double>(neighbour_count)));
}


double time_domain_weaker_peak_prominence(std::size_t fft_size,
                                          double separation_hz,
                                          bool use_hann) {
    std::vector<std::complex<double>> samples(fft_size);
    for (std::size_t i = 0u; i < fft_size; ++i) {
        const double index = static_cast<double>(i);
        const double window = use_hann
            ? 0.5 - 0.5 * std::cos(2.0 * 3.14159265358979323846 * index /
                                   static_cast<double>(fft_size - 1u))
            : 1.0;
        const double lower_phase = 2.0 * 3.14159265358979323846 *
            (1000.0 - separation_hz * 0.5) * index / kRate;
        const double upper_phase = 2.0 * 3.14159265358979323846 *
            (1000.0 + separation_hz * 0.5) * index / kRate;
        samples[i] = std::complex<double>(
            window * (std::sin(lower_phase) + 0.5 * std::sin(upper_phase)),
            0.0);
    }
    radix2_fft(samples);
    std::vector<double> psd(fft_size / 2u + 1u, 0.0);
    const double bin_width = kRate / static_cast<double>(fft_size);
    for (std::size_t bin = 0u; bin < psd.size(); ++bin) {
        const double one_sided =
            (bin == 0u || bin == fft_size / 2u) ? 1.0 : 2.0;
        psd[bin] = one_sided * std::norm(samples[bin]);
    }
    const double weaker_frequency = 1000.0 + separation_hz * 0.5;
    const std::size_t first = static_cast<std::size_t>(std::ceil(
        (weaker_frequency - 12.0) / bin_width));
    const std::size_t last = std::min(psd.size() - 1u,
        static_cast<std::size_t>(std::floor(
            (weaker_frequency + 12.0) / bin_width)));
    assert(first <= last);
    std::size_t peak_bin = first;
    for (std::size_t bin = first + 1u; bin <= last; ++bin)
        if (psd[bin] > psd[peak_bin]) peak_bin = bin;
    return fixed_hz_peak_prominence(
        psd, fft_size, kRate, peak_bin, 30.0);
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

    // Characterize the fixed-bin neighbourhood confound using the same
    // physical Gaussian peak width at several FFT resolutions. This is an
    // intentional diagnostic assertion: current prominence is NOT resolution
    // invariant and must not be compared across FFT sizes as if it were.
    std::array<double, 3> resolution_prominence{};
    const std::array<std::size_t, 3> fft_sizes{{4096u, 8192u, 16384u}};
    for (std::size_t test_index = 0; test_index < fft_sizes.size(); ++test_index) {
        const std::size_t fft_size = fft_sizes[test_index];
        const std::size_t bin_count = fft_size / 2u + 1u;
        const double resolution = kRate / static_cast<double>(fft_size);
        std::vector<double> spectrum(bin_count, 1.0e-9);
        const std::size_t center_bin =
            static_cast<std::size_t>(std::llround(1000.0 / resolution));
        const double center_hz = static_cast<double>(center_bin) * resolution;
        for (std::size_t bin = 1u; bin < bin_count; ++bin) {
            const double frequency = static_cast<double>(bin) * resolution;
            const double offset = (frequency - center_hz) / 30.0;
            spectrum[bin] += 1.0e-6 * std::exp(-0.5 * offset * offset);
        }
        BarkBandMap resolution_map{};
        assert(make_bark_band_map(kRate, resolution_map));
        TonalityPsdView resolution_view{
            spectrum.data(), spectrum.size(), fft_size, kRate};
        TonalityFeatureFrame resolution_result{};
        assert(extract_bark_tonality_features(
            resolution_view, resolution_map, config, resolution_result));
        std::size_t containing_band = kBarkBandCount;
        for (std::size_t i = 0; i < kBarkBandCount; ++i) {
            if (1000.0 >= resolution_map.bands[i].lower_hz &&
                1000.0 < resolution_map.bands[i].usable_upper_hz) {
                containing_band = i;
                break;
            }
        }
        assert(containing_band < kBarkBandCount);
        assert(resolution_result.bands[containing_band].status ==
               TonalityFeatureStatus::valid);
        resolution_prominence[test_index] =
            resolution_result.bands[containing_band].peak_prominence_db;
    }
    const auto [minimum_prominence, maximum_prominence] =
        std::minmax_element(resolution_prominence.begin(),
                           resolution_prominence.end());
    assert(*maximum_prominence - *minimum_prominence > 0.5);


    // Time-domain counterfactual: the same physical sinusoid is rendered
    // through rectangular/Hann windows, at bin-centred and off-bin frequencies.
    // This characterizes window leakage and FFT-grid interaction; it is not a
    // claim that either window's output is perceptually correct.
    const std::array<std::size_t, 3> time_fft_sizes{{4096u, 8192u, 16384u}};
    std::array<double, 3> rectangular_off_bin{};
    std::array<double, 3> hann_off_bin{};
    for (std::size_t i = 0u; i < time_fft_sizes.size(); ++i) {
        const std::size_t n = time_fft_sizes[i];
        const double bin_width = kRate / static_cast<double>(n);
        const double bin_centered = std::round(1000.0 / bin_width) * bin_width;
        const double off_bin = 1000.37;
        rectangular_off_bin[i] =
            time_domain_tone_prominence(n, off_bin, false);
        hann_off_bin[i] =
            time_domain_tone_prominence(n, off_bin, true);
        const double rectangular_centered =
            time_domain_tone_prominence(n, bin_centered, false);
        const double hann_centered =
            time_domain_tone_prominence(n, bin_centered, true);
        assert(std::isfinite(rectangular_centered));
        assert(std::isfinite(hann_centered));
        assert(std::isfinite(rectangular_off_bin[i]));
        assert(std::isfinite(hann_off_bin[i]));
    }
    const auto [rect_min, rect_max] =
        std::minmax_element(rectangular_off_bin.begin(),
                           rectangular_off_bin.end());
    const auto [hann_min, hann_max] =
        std::minmax_element(hann_off_bin.begin(), hann_off_bin.end());
    assert(*rect_max - *rect_min > 4.0);
    assert(*hann_max - *hann_min > 1.0);

    assert(std::abs(rectangular_off_bin[0] - hann_off_bin[0]) > 1.0);

    // Time-domain two-tone resolution counterfactual. At 4096 samples,
    // 20 Hz-separated partials merge into one dominant maximum for both
    // windows, while 80 Hz separation yields two. At 8192 samples, the
    // 20 Hz pair becomes two maxima. This is window/resolution sensitivity,
    // not a universal perceptual resolvability threshold.
    for (const bool use_hann : {false, true}) {
        assert(time_domain_two_tone_peak_count(4096u, 20.0, use_hann) == 1u);
        assert(time_domain_two_tone_peak_count(4096u, 80.0, use_hann) == 2u);
        assert(time_domain_two_tone_peak_count(8192u, 20.0, use_hann) == 2u);
    }

    // The experimental fixed-30-Hz reference should report stronger evidence
    // for the weaker component when it is well separated than when the pair
    // is unresolved/partially merged. This is a fixture-specific diagnostic.
    for (const std::size_t n : {4096u, 8192u, 16384u}) {
        for (const bool use_hann : {false, true}) {
            const double close_prominence =
                time_domain_weaker_peak_prominence(n, 20.0, use_hann);
            const double separated_prominence =
                time_domain_weaker_peak_prominence(n, 80.0, use_hann);
            assert(std::isfinite(close_prominence));
            assert(std::isfinite(separated_prominence));
            assert(separated_prominence > close_prominence + 3.0);
        }
    }


    // Research-only alternative: define the local reference in physical Hz,
    // not a fixed number of FFT bins. On a fixed 30 Hz Gaussian peak, this
    // reduces the observed FFT-resolution spread. This does not yet account
    // for window main-lobe shape and is not a production estimator.
    std::array<double, 3> fixed_hz_prominence{};
    std::array<double, 3> fixed_bin_prominence{};
    for (std::size_t i = 0u; i < fft_sizes.size(); ++i) {
        const std::size_t n = fft_sizes[i];
        const std::size_t count = n / 2u + 1u;
        const double resolution = kRate / static_cast<double>(n);
        std::vector<double> spectrum(count, 1.0e-9);
        const std::size_t center_bin =
            static_cast<std::size_t>(std::llround(1000.0 / resolution));
        const double center_hz = static_cast<double>(center_bin) * resolution;
        for (std::size_t bin = 1u; bin < count; ++bin) {
            const double frequency = static_cast<double>(bin) * resolution;
            const double offset = (frequency - center_hz) / 30.0;
            spectrum[bin] += 1.0e-6 * std::exp(-0.5 * offset * offset);
        }
        fixed_hz_prominence[i] = fixed_hz_peak_prominence(
            spectrum, n, kRate, center_bin, 30.0);
        BarkBandMap local_map{};
        assert(make_bark_band_map(kRate, local_map));
        TonalityPsdView local_view{ spectrum.data(), spectrum.size(), n, kRate };
        TonalityFeatureFrame local_features{};
        TonalityFeatureConfig local_config{};
        assert(extract_bark_tonality_features(
            local_view, local_map, local_config, local_features));
        for (std::size_t band_index = 0u; band_index < kBarkBandCount; ++band_index) {
            if (center_hz >= local_map.bands[band_index].lower_hz &&
                center_hz < local_map.bands[band_index].usable_upper_hz) {
                assert(local_features.bands[band_index].status ==
                       TonalityFeatureStatus::valid);
                fixed_bin_prominence[i] =
                    local_features.bands[band_index].peak_prominence_db;
                break;
            }
        }
    }
    const auto [fixed_hz_min, fixed_hz_max] =
        std::minmax_element(fixed_hz_prominence.begin(),
                           fixed_hz_prominence.end());
    const auto [fixed_bin_min, fixed_bin_max] =
        std::minmax_element(fixed_bin_prominence.begin(),
                           fixed_bin_prominence.end());
    assert(*fixed_hz_max - *fixed_hz_min < 0.2);
    assert(*fixed_bin_max - *fixed_bin_min > 0.5);


    // Two-tone counterfactual: close partials share the fixed-Hz reference
    // neighbourhood, while wider-separated partials should be more isolated.
    // Both fixtures have the same component amplitudes and narrow Gaussian
    // spectral lobes; this is a PSD-level diagnostic, not a time-domain model.
    auto two_tone_psd = [](double separation_hz) {
        std::vector<double> psd(kBins, 1.0e-9);
        const double resolution = kRate / static_cast<double>(kFft);
        for (std::size_t bin = 1u; bin < kBins; ++bin) {
            const double hz = static_cast<double>(bin) * resolution;
            const double lower = 1000.0 - separation_hz * 0.5;
            const double upper = 1000.0 + separation_hz * 0.5;
            const double lo = (hz - lower) / 3.0;
            const double hi = (hz - upper) / 3.0;
            psd[bin] += 1.0e-6 * std::exp(-0.5 * lo * lo);
            psd[bin] += 1.0e-6 * std::exp(-0.5 * hi * hi);
        }
        return psd;
    };
    auto lower_peak_prominence = [](const std::vector<double>& psd,
                                    double separation_hz) {
        const double resolution = kRate / static_cast<double>(kFft);
        const double target = 1000.0 - separation_hz * 0.5;
        const std::size_t center = static_cast<std::size_t>(
            std::llround(target / resolution));
        std::size_t peak_bin = center;
        const std::size_t radius = static_cast<std::size_t>(
            std::ceil(6.0 / resolution));
        for (std::size_t bin = center > radius ? center - radius : 1u;
             bin <= std::min(center + radius, psd.size() - 1u); ++bin) {
            if (psd[bin] > psd[peak_bin]) peak_bin = bin;
        }
        return fixed_hz_peak_prominence(
            psd, kFft, kRate, peak_bin, 30.0);
    };
    const auto close_pair = two_tone_psd(20.0);
    const auto separated_pair = two_tone_psd(80.0);
    const double close_pair_prominence =
        lower_peak_prominence(close_pair, 20.0);
    const double separated_pair_prominence =
        lower_peak_prominence(separated_pair, 80.0);
    assert(std::isfinite(close_pair_prominence));
    assert(std::isfinite(separated_pair_prominence));
    assert(separated_pair_prominence > close_pair_prominence + 3.0);

    // Relative-level counterfactual for a separated pair. Hold the upper
    // partial fixed and sweep the lower partial's amplitude. This PSD fixture
    // checks ordering and peak-location stability only; it is not a calibrated
    // estimator or a perceptual masking experiment.
    auto relative_level_pair = [](double lower_amplitude) {
        std::vector<double> psd(kBins, 1.0e-12);
        const double bin_width = kRate / static_cast<double>(kFft);
        for (std::size_t bin = 1u; bin < kBins; ++bin) {
            const double hz = static_cast<double>(bin) * bin_width;
            const double lower_offset = (hz - 960.0) / 3.0;
            const double upper_offset = (hz - 1040.0) / 3.0;
            psd[bin] += lower_amplitude * lower_amplitude *
                std::exp(-0.5 * lower_offset * lower_offset);
            psd[bin] += std::exp(-0.5 * upper_offset * upper_offset);
        }
        return psd;
    };
    std::array<double, 4> relative_level_prominence{};
    std::array<double, 4> relative_level_location_error{};
    const std::array<double, 4> lower_amplitudes{{0.125, 0.25, 0.5, 1.0}};
    for (std::size_t i = 0u; i < lower_amplitudes.size(); ++i) {
        const auto psd = relative_level_pair(lower_amplitudes[i]);
        const double bin_width = kRate / static_cast<double>(kFft);
        const std::size_t center = static_cast<std::size_t>(
            std::llround(960.0 / bin_width));
        const std::size_t radius = static_cast<std::size_t>(
            std::ceil(6.0 / bin_width));
        std::size_t peak_bin = center;
        for (std::size_t bin = center - radius; bin <= center + radius; ++bin)
            if (psd[bin] > psd[peak_bin]) peak_bin = bin;
        relative_level_location_error[i] = std::abs(
            static_cast<double>(peak_bin) * bin_width - 960.0);
        relative_level_prominence[i] = fixed_hz_peak_prominence(
            psd, kFft, kRate, peak_bin, 30.0);
        assert(std::isfinite(relative_level_prominence[i]));
    }
    for (std::size_t i = 1u; i < relative_level_prominence.size(); ++i) {
        assert(relative_level_prominence[i] > relative_level_prominence[i - 1u]);
        assert(relative_level_location_error[i] <= 6.0);
    }

    // Matched-energy narrow-band noise counterfactual. The deterministic
    // noise PSD is spread over the same Bark band as a narrow spectral tone;
    // total in-band power is normalized to match. SFM is compared as a
    // mathematical concentration descriptor, not a perceptual label.
    std::vector<double> narrow_tone(kBins, 0.0);
    std::vector<double> narrow_noise(kBins, 0.0);
    const double resolution = kRate / static_cast<double>(kFft);
    std::size_t tone_band = kBarkBandCount;
    for (std::size_t i = 0u; i < kBarkBandCount; ++i) {
        if (1000.0 >= map.bands[i].lower_hz &&
            1000.0 < map.bands[i].usable_upper_hz) {
            tone_band = i;
            break;
        }
    }
    assert(tone_band < kBarkBandCount);
    double tone_energy = 0.0;
    std::uint32_t noise_state = 0x6d2b79f5u;
    for (std::size_t bin = 1u; bin < kBins; ++bin) {
        const double hz = static_cast<double>(bin) * resolution;
        if (hz < map.bands[tone_band].lower_hz ||
            hz >= map.bands[tone_band].usable_upper_hz) continue;
        const double offset = (hz - 1000.0) / 3.0;
        narrow_tone[bin] = std::exp(-0.5 * offset * offset);
        tone_energy += narrow_tone[bin];
        noise_state ^= noise_state << 13u;
        noise_state ^= noise_state >> 17u;
        noise_state ^= noise_state << 5u;
        narrow_noise[bin] = 0.25 + static_cast<double>(noise_state) /
            static_cast<double>(std::numeric_limits<std::uint32_t>::max());
    }
    double noise_energy = 0.0;
    for (std::size_t bin = 1u; bin < kBins; ++bin)
        noise_energy += narrow_noise[bin];
    assert(tone_energy > 0.0 && noise_energy > 0.0);
    for (std::size_t bin = 1u; bin < kBins; ++bin)
        narrow_noise[bin] *= tone_energy / noise_energy;
    TonalityPsdView tone_view{
        narrow_tone.data(), narrow_tone.size(), kFft, kRate};
    TonalityPsdView noise_view{
        narrow_noise.data(), narrow_noise.size(), kFft, kRate};
    TonalityFeatureFrame tone_features{};
    TonalityFeatureFrame noise_features{};
    assert(extract_bark_tonality_features(
        tone_view, map, config, tone_features));
    assert(extract_bark_tonality_features(
        noise_view, map, config, noise_features));
    assert(tone_features.bands[tone_band].status == TonalityFeatureStatus::valid);
    assert(noise_features.bands[tone_band].status == TonalityFeatureStatus::valid);
    assert(tone_features.bands[tone_band].partial_spectral_flatness <
           noise_features.bands[tone_band].partial_spectral_flatness);

    return 0;
}
