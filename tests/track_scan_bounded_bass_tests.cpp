#include "core/track_scan_session.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <iostream>
#include <vector>

using namespace dsp;

namespace {
constexpr double kPi = 3.14159265358979323846;
constexpr std::array<double, 4> kProbeFrequencies{{40.0, 80.0, 180.0, 350.0}};

TrackAnalysisSummary scan_sine(double frequency, double sample_rate) {
    AdaptiveTrackScanSession scan;
    constexpr double duration = 4.0;
    const std::size_t frames = static_cast<std::size_t>(sample_rate * duration);
    if (!scan.begin(duration)) return {};
    constexpr std::size_t block_size = 1024;
    std::vector<float> pcm(block_size);
    for (std::size_t offset = 0; offset < frames;) {
        const std::size_t count = std::min(block_size, frames - offset);
        for (std::size_t i = 0; i < count; ++i) {
            const double t = static_cast<double>(offset + i) / sample_rate;
            pcm[i] = static_cast<float>(0.5 * std::sin(2.0 * kPi * frequency * t));
        }
        if (!scan.add_audio_block(pcm.data(), count, 1, sample_rate)) return {};
        offset += count;
    }
    if (!scan.finalize()) return {};
    return scan.snapshot().analysis;
}
}

int main() {
    for (double sample_rate : {44100.0, 96000.0}) {
        for (std::size_t expected = 0; expected < kProbeFrequencies.size(); ++expected) {
            const auto summary = scan_sine(kProbeFrequencies[expected], sample_rate);
            if (summary.spectral_confidence < 0.99f) return 1;
            const auto strongest = static_cast<std::size_t>(
                std::distance(summary.bounded_bass_band_rms_db.begin(),
                    std::max_element(summary.bounded_bass_band_rms_db.begin(),
                                     summary.bounded_bass_band_rms_db.end())));
            if (strongest != expected) {
                std::cerr << kProbeFrequencies[expected] << " Hz at "
                          << sample_rate << " Hz selected bounded bass band "
                          << strongest << " instead of " << expected << "\n";
                return 2;
            }
        }
    }

    // The bounded measurements must retain gain invariance just like the
    // legacy normalized spectral prominence measurements.
    AdaptiveTrackScanSession loud_scan, quiet_scan;
    constexpr double sample_rate = 48000.0;
    constexpr std::size_t frames = 48000 * 2;
    if (!loud_scan.begin(2.0) || !quiet_scan.begin(2.0)) return 3;
    std::vector<float> loud(1024), quiet(1024);
    for (std::size_t offset = 0; offset < frames;) {
        const std::size_t count = std::min<std::size_t>(1024, frames - offset);
        for (std::size_t i = 0; i < count; ++i) {
            const double sample = std::sin(2.0 * kPi * 80.0 *
                                            static_cast<double>(offset + i) / sample_rate);
            loud[i] = static_cast<float>(0.5 * sample);
            quiet[i] = static_cast<float>(0.1258925412 * sample);
        }
        if (!loud_scan.add_audio_block(loud.data(), count, 1, sample_rate) ||
            !quiet_scan.add_audio_block(quiet.data(), count, 1, sample_rate)) return 4;
        offset += count;
    }
    if (!loud_scan.finalize() || !quiet_scan.finalize()) return 5;
    const auto loud_summary = loud_scan.snapshot().analysis;
    const auto quiet_summary = quiet_scan.snapshot().analysis;
    for (std::size_t band = 0; band < 4; ++band) {
        if (std::fabs(loud_summary.bounded_bass_band_prominence_db[band] -
                      quiet_summary.bounded_bass_band_prominence_db[band]) > 0.15f) {
            std::cerr << "bounded bass gain invariance failed in band " << band << "\n";
            return 6;
        }
    }
    return 0;
}
