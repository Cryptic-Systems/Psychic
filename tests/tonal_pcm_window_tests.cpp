#include "audio/psychoacoustic/tonal_pcm_window.h"

#include <algorithm>
#include <cassert>
#include <cmath>
#include <complex>
#include <limits>
#include <cstddef>
#include <vector>

using namespace dsp::psychoacoustic::research;

int main() {
    constexpr std::size_t n = 8192u;
    constexpr std::size_t channels = 2u;
    constexpr double rate = 48000.0;
    constexpr double f0 = 1000.0;
    std::vector<float> pcm(n * channels);
    for (std::size_t i = 0; i < n; ++i) {
        const double phase = 2.0 * 3.14159265358979323846 *
            f0 * static_cast<double>(i) / rate;
        const float sample = static_cast<float>(
            0.45 * std::sin(phase) + 0.20 * std::sin(2.0 * phase) +
            0.10 * std::sin(3.0 * phase));
        pcm[i * channels] = sample;
        pcm[i * channels + 1u] = -sample; // Anti-phase: waveform downmix would cancel.
    }
    std::vector<std::complex<double>> fft(n);
    std::vector<double> psd(n / 2u + 1u);
    TonalPcmWindowInput input{};
    input.interleaved_pcm = pcm.data();
    input.frame_count = n;
    input.channel_count = channels;
    input.sample_rate_hz = rate;
    input.frame_start_seconds = 12.5;
    input.hop_size = 4096u;
    TonalPcmWindowWorkspace workspace{fft.data(), fft.size(), psd.data(), psd.size()};
    TonalityFeatureConfig tonality_config{};
    HarmonicityConfig harmonicity_config{};
    TonalPcmWindowResult result{};
    assert(analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                    workspace, result));
    assert(result.valid);
    assert(result.frame_start_seconds == 12.5);
    assert(std::abs(result.frame_end_seconds - (12.5 + n / rate)) < 1.0e-12);
    assert(result.sample_rate_hz == rate && result.fft_size == n);
    assert(result.hop_size == 4096u && result.channel_count == channels);
    assert(result.channel_power_averaged);
    assert(result.window_function == TonalWindowFunction::hann_symmetric_n_minus_one);
    assert(result.psd_normalization ==
           TonalPsdNormalization::one_sided_power_per_hz_window_energy);
    assert(result.harmonicity.status == HarmonicityStatus::valid);
    assert(std::abs(result.harmonicity.candidate_fundamental_hz - f0) < 8.0);
    assert(result.harmonicity.matched_harmonic_count >= 3u);

    // Channel-power averaging is invariant to channel count and polarity.
    // Eight-channel layouts are accepted by the API, but this test only
    // verifies the documented equal-channel-power average; it does not claim
    // a surround downmix or perceptual weighting policy.
    const std::vector<double> stereo_reference_psd = psd;
    constexpr std::size_t eight_channels = 8u;
    std::vector<float> eight_channel_pcm(n * eight_channels);
    for (std::size_t i = 0; i < n; ++i) {
        const float sample = pcm[i * channels];
        for (std::size_t channel = 0; channel < eight_channels; ++channel)
            eight_channel_pcm[i * eight_channels + channel] =
                (channel & 1u) ? -sample : sample;
    }
    input.interleaved_pcm = eight_channel_pcm.data();
    input.channel_count = eight_channels;
    assert(analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                    workspace, result));
    assert(result.channel_count == eight_channels);
    for (std::size_t bin = 0; bin < psd.size(); ++bin)
        assert(std::abs(psd[bin] - stereo_reference_psd[bin]) <=
               std::max(1.0e-18, stereo_reference_psd[bin] * 1.0e-10));

    // At the minimum supported sample rate, bands above Nyquist must be
    // explicitly unobservable rather than reported as silent or valid.
    constexpr double low_rate = 8000.0;
    std::vector<float> low_rate_pcm(n * 2u);
    for (std::size_t i = 0; i < n; ++i) {
        const float sample = static_cast<float>(0.3 * std::sin(
            2.0 * 3.14159265358979323846 * 1000.0 *
            static_cast<double>(i) / low_rate));
        low_rate_pcm[i * 2u] = sample;
        low_rate_pcm[i * 2u + 1u] = -sample;
    }
    input.interleaved_pcm = low_rate_pcm.data();
    input.channel_count = 2u;
    input.sample_rate_hz = low_rate;
    assert(analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                    workspace, result));
    bool saw_unobservable = false;
    for (const auto& feature : result.tonality.bands) {
        if (feature.status == TonalityFeatureStatus::not_observable)
            saw_unobservable = true;
    }
    assert(saw_unobservable);

    // A DC-only signal is not itself a Bark-band bin. The symmetric Hann
    // window can spread DC energy into neighbouring bins, so this deliberately
    // checks only the frequency-domain boundary contract, not silence.
    std::fill(low_rate_pcm.begin(), low_rate_pcm.end(), 0.25f);
    input.interleaved_pcm = low_rate_pcm.data();
    assert(analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                    workspace, result));
    for (const auto& feature : result.tonality.bands) {
        if (feature.status == TonalityFeatureStatus::valid)
            assert(feature.peak_frequency_hz > 0.0 &&
                   feature.peak_frequency_hz < low_rate * 0.5);
    }

    // A Nyquist-alternating signal is likewise bounded to the final bin;
    // it must not produce an out-of-range reported frequency.
    for (std::size_t i = 0; i < n; ++i) {
        const float sample = (i & 1u) ? -0.25f : 0.25f;
        low_rate_pcm[i * 2u] = sample;
        low_rate_pcm[i * 2u + 1u] = -sample;
    }
    assert(analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                    workspace, result));
    for (const auto& feature : result.tonality.bands) {
        if (feature.status == TonalityFeatureStatus::valid)
            assert(feature.peak_frequency_hz > 0.0 &&
                   feature.peak_frequency_hz < low_rate * 0.5);
    }

    // Restore the original stereo fixture for the timestamp and invalid-input
    // checks below.
    input.interleaved_pcm = pcm.data();
    input.channel_count = channels;
    input.sample_rate_hz = rate;

    // Disjoint windows retain independent timestamps; no continuity is inferred.
    input.frame_start_seconds = 42.0;
    assert(analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                    workspace, result));
    assert(result.frame_start_seconds == 42.0);

    // Invalid samples fail closed and clear the result.
    pcm[10] = std::numeric_limits<float>::quiet_NaN();
    assert(!analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                     workspace, result));
    assert(!result.valid);
    assert(result.fft_size == 0u);

    // Invalid geometry and insufficient scratch are rejected.
    pcm[10] = 0.0f;
    input.hop_size = n + 1u;
    assert(!analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                     workspace, result));
    input.hop_size = 4096u;
    workspace.fft_capacity = n - 1u;
    assert(!analyze_tonal_pcm_window(input, tonality_config, harmonicity_config,
                                     workspace, result));
    return 0;
}
