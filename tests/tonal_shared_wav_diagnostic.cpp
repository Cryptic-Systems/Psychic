// Research-only Tonal diagnostic bridge for one shared-scene PCM16 WAV frame.
// Uses the existing test-side Bark extractor; it is not a production PSD path.
#include "psychoacoustic_tonality_features.h"
#include "psychoacoustic_harmonicity.h"

#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

namespace {
constexpr std::size_t kFftSize = 8192u;
constexpr std::size_t kHopSize = 4096u;
constexpr double kPi = 3.14159265358979323846;

uint16_t u16(const std::vector<uint8_t>& b, std::size_t p) {
    return static_cast<uint16_t>(b[p]) |
           static_cast<uint16_t>(static_cast<uint16_t>(b[p + 1]) << 8);
}
uint32_t u32(const std::vector<uint8_t>& b, std::size_t p) {
    return static_cast<uint32_t>(b[p]) |
           (static_cast<uint32_t>(b[p + 1]) << 8) |
           (static_cast<uint32_t>(b[p + 2]) << 16) |
           (static_cast<uint32_t>(b[p + 3]) << 24);
}
bool tag(const std::vector<uint8_t>& b, std::size_t p, const char* s) {
    return p + 4 <= b.size() && b[p] == s[0] && b[p + 1] == s[1] &&
           b[p + 2] == s[2] && b[p + 3] == s[3];
}
int fail(const char* message) {
    std::cerr << "tonal_shared_wav_diagnostic: " << message << "\n";
    return 2;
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
        const double angle = -2.0 * kPi / static_cast<double>(length);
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
const char* harmonicity_status_name(dsp::psychoacoustic::research::HarmonicityStatus s) {
    using S = dsp::psychoacoustic::research::HarmonicityStatus;
    switch (s) {
        case S::valid: return "valid";
        case S::insufficient_bins: return "insufficient_bins";
        case S::insufficient_peaks: return "insufficient_peaks";
        case S::insufficient_harmonics: return "insufficient_harmonics";
        case S::silence_or_below_floor: return "silence_or_below_floor";
        case S::invalid_input: return "invalid_input";
        case S::numerical_failure: return "numerical_failure";
        case S::not_observable: return "not_observable";
    }
    return "invalid_input";
}
const char* status_name(dsp::psychoacoustic::research::TonalityFeatureStatus s) {
    using S = dsp::psychoacoustic::research::TonalityFeatureStatus;
    switch (s) {
        case S::valid: return "valid";
        case S::insufficient_resolution: return "insufficient_resolution";
        case S::insufficient_bins: return "insufficient_bins";
        case S::silence_or_below_floor: return "silence_or_below_floor";
        case S::invalid_input: return "invalid_input";
        case S::numerical_failure: return "numerical_failure";
        case S::not_observable: return "not_observable";
    }
    return "invalid_input";
}
}

int main(int argc, char** argv) {
    using namespace dsp::psychoacoustic;
    using namespace dsp::psychoacoustic::research;
    if (argc != 2) return fail("usage: tonal_shared_wav_diagnostic <pcm16-wav-path>");
    std::ifstream input(argv[1], std::ios::binary | std::ios::ate);
    if (!input) return fail("cannot open WAV");
    const auto file_end = input.tellg();
    constexpr std::streamoff kMaxBytes = 512LL * 1024LL * 1024LL;
    if (file_end < 12 || file_end > kMaxBytes) return fail("WAV size outside supported bounds");
    std::vector<uint8_t> bytes(static_cast<std::size_t>(file_end));
    input.seekg(0);
    if (!input.read(reinterpret_cast<char*>(bytes.data()), static_cast<std::streamsize>(file_end)))
        return fail("truncated WAV read");
    if (!tag(bytes, 0, "RIFF") || !tag(bytes, 8, "WAVE"))
        return fail("not a RIFF/WAVE file");
    if (static_cast<uint64_t>(u32(bytes, 4)) + 8ULL != bytes.size())
        return fail("RIFF length does not match file length");

    bool have_fmt = false, have_data = false;
    uint16_t format = 0, channels = 0, bits = 0, align = 0;
    uint32_t rate = 0;
    std::size_t data_offset = 0, data_size = 0, cursor = 12;
    while (cursor + 8 <= bytes.size()) {
        const uint32_t size = u32(bytes, cursor + 4);
        const std::size_t payload = cursor + 8;
        if (static_cast<uint64_t>(payload) + size > bytes.size())
            return fail("WAV chunk exceeds file bounds");
        if (tag(bytes, cursor, "fmt ")) {
            if (have_fmt || size < 16) return fail("invalid or duplicate fmt chunk");
            format = u16(bytes, payload);
            channels = u16(bytes, payload + 2);
            rate = u32(bytes, payload + 4);
            align = u16(bytes, payload + 12);
            bits = u16(bytes, payload + 14);
            have_fmt = true;
        } else if (tag(bytes, cursor, "data")) {
            if (have_data) return fail("multiple data chunks unsupported");
            data_offset = payload;
            data_size = size;
            have_data = true;
        }
        const uint64_t next = static_cast<uint64_t>(payload) + size + (size & 1U);
        if (next > bytes.size()) return fail("invalid WAV chunk padding");
        cursor = static_cast<std::size_t>(next);
    }
    if (cursor != bytes.size() || !have_fmt || !have_data)
        return fail("missing fmt/data chunk or malformed chunk table");
    if (format != 1 || bits != 16 || channels == 0 || channels > 8 ||
        rate < 8000 || rate > 384000 || align != channels * 2 ||
        data_size == 0 || data_size % align != 0)
        return fail("unsupported PCM format or invalid frame geometry");

    const std::size_t total_frames = data_size / align;
    if (total_frames < kFftSize) return fail("WAV shorter than one Tonal frame");
    const std::size_t centered = (total_frames - kFftSize) / 2u;
    const std::size_t frame_start = (centered / kHopSize) * kHopSize;
    const double start_seconds = static_cast<double>(frame_start) / rate;
    const double end_seconds = static_cast<double>(frame_start + kFftSize) / rate;

    // Compute each channel's PSD independently, then average channel power.
    // Averaging waveforms before the FFT can cancel legitimate tonal content
    // in anti-phase stereo material. The power-domain average avoids that
    // failure while keeping the output a single, explicitly mono-equivalent
    // diagnostic spectrum. This is not a binaural or spatial estimator.
    std::vector<std::vector<std::complex<double>>> channel_fft(
        channels, std::vector<std::complex<double>>(kFftSize));
    double window_energy = 0.0;
    for (std::size_t i = 0; i < kFftSize; ++i) {
        const double window = 0.5 - 0.5 * std::cos(
            2.0 * kPi * static_cast<double>(i) / static_cast<double>(kFftSize - 1u));
        window_energy += window * window;
        const std::size_t sample_frame = frame_start + i;
        const std::size_t p = data_offset + sample_frame * align;
        for (std::size_t channel = 0; channel < channels; ++channel) {
            const uint16_t raw = u16(bytes, p + channel * 2u);
            const int32_t signed_sample = raw < 0x8000U
                ? static_cast<int32_t>(raw) : static_cast<int32_t>(raw) - 65536;
            const double sample = static_cast<double>(signed_sample) / 32768.0;
            channel_fft[channel][i] = std::complex<double>(window * sample, 0.0);
        }
    }
    for (auto& channel : channel_fft) radix2_fft(channel);

    std::vector<double> psd(kFftSize / 2u + 1u, 0.0);
    for (std::size_t bin = 0; bin < psd.size(); ++bin) {
        const double one_sided = (bin == 0u || bin == kFftSize / 2u) ? 1.0 : 2.0;
        double channel_power = 0.0;
        for (const auto& channel : channel_fft)
            channel_power += std::norm(channel[bin]);
        psd[bin] = one_sided * channel_power /
                   (static_cast<double>(channels) * static_cast<double>(rate) *
                    window_energy);
    }

    BarkBandMap map{};
    if (!make_bark_band_map(static_cast<double>(rate), map))
        return fail("could not construct Bark map");
    TonalityPsdView view{psd.data(), psd.size(), kFftSize, static_cast<double>(rate)};
    TonalityFeatureConfig config{};
    TonalityFeatureFrame result{};
    if (!extract_bark_tonality_features(view, map, config, result))
        return fail("Bark extractor rejected research PSD");

    const std::size_t frame_index = frame_start / kHopSize;
    std::cout.precision(12);
    std::cout << "{\"frame_index\":" << frame_index
              << ",\"start_seconds\":" << start_seconds
              << ",\"end_seconds\":" << end_seconds
              << ",\"sample_rate_hz\":" << rate
              << ",\"fft_size\":" << kFftSize
              << ",\"hop_size\":" << kHopSize
              << ",\"window_id\":\"hann-symmetric-n-minus-one\""
              << ",\"psd_normalization\":\"one-sided-power-per-hz-window-energy\""
              << ",\"psd_reference\":\"radix2-fft-research-bridge-v1\""
              << ",\"bands\":[";
    for (std::size_t i = 0; i < kBarkBandCount; ++i) {
        if (i) std::cout << ',';
        const auto& band = result.bands[i];
        std::size_t expected = 0;
        const double bin_width = static_cast<double>(rate) / kFftSize;
        for (std::size_t bin = 1; bin < psd.size(); ++bin) {
            const double hz = static_cast<double>(bin) * bin_width;
            if (hz >= map.bands[i].lower_hz && hz < map.bands[i].usable_upper_hz)
                ++expected;
        }
        std::cout << "{\"status\":\"" << status_name(band.status)
                  << "\",\"valid_bin_count\":" << band.valid_bin_count
                  << ",\"expected_bin_count\":" << expected
                  << ",\"partial_spectral_flatness\":" << band.partial_spectral_flatness
                  << ",\"peak_prominence_db\":" << band.peak_prominence_db
                  << ",\"peak_energy_concentration\":" << band.peak_energy_concentration
                  << ",\"peak_frequency_hz\":" << band.peak_frequency_hz << '}';
    }
    HarmonicityPsdView harmonicity_view{psd.data(), psd.size(), kFftSize,
                                         static_cast<double>(rate)};
    HarmonicityConfig harmonicity_config{};
    HarmonicityEstimate harmonicity{};
    if (!estimate_spectral_harmonicity(harmonicity_view, harmonicity_config, harmonicity))
        return fail("harmonicity estimator rejected research PSD");
    std::cout << "],\\"harmonicity\\":{"
              << "\\"status\\":\\"" << harmonicity_status_name(harmonicity.status) << "\\""
              << ",\\"candidate_fundamental_hz\\":" << harmonicity.candidate_fundamental_hz
              << ",\\"harmonic_peak_power_fraction\\":" << harmonicity.harmonic_peak_power_fraction
              << ",\\"detected_peak_count\\":" << harmonicity.detected_peak_count
              << ",\\"matched_harmonic_count\\":" << harmonicity.matched_harmonic_count
              << ",\\"maximum_harmonic_index\\":" << harmonicity.maximum_harmonic_index
              << "}}\\n";
    return 0;
}
