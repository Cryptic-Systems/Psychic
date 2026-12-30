#include "core/track_scan_session.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <vector>

using namespace dsp;

namespace {
constexpr double kPi = 3.14159265358979323846;
constexpr std::array<double, 8> kCenters{{50.0,100.0,200.0,400.0,800.0,1600.0,3200.0,6400.0}};

TrackAnalysisSummary scan_sine(double frequency, double amplitude,
                               double sample_rate) {
    AdaptiveTrackScanSession scan;
    const std::size_t frames = static_cast<std::size_t>(sample_rate * 3.0);
    if (!scan.begin(3.0)) return {};
    constexpr std::size_t kBlock = 1024;
    std::vector<float> pcm(kBlock);
    std::size_t offset = 0;
    while (offset < frames) {
        const std::size_t count = std::min(kBlock, frames - offset);
        for (std::size_t i = 0; i < count; ++i) {
            const double t = static_cast<double>(offset + i) / sample_rate;
            pcm[i] = static_cast<float>(amplitude * std::sin(2.0 * kPi * frequency * t));
        }
        if (!scan.add_audio_block(pcm.data(), count, 1, sample_rate)) return {};
        offset += count;
    }
    if (!scan.finalize()) return {};
    return scan.snapshot().analysis;
}
}

int main() {
    // Verify each documented centre excites its corresponding band most
    // strongly at both supported analysis sample rates.
    for (double rate : {44100.0, 96000.0}) {
        for (std::size_t expected = 0; expected < kCenters.size(); ++expected) {
            const auto summary = scan_sine(kCenters[expected], 0.5, rate);
            if (summary.spectral_confidence < 0.99f) return 1;
            const auto strongest = static_cast<std::size_t>(
                std::distance(summary.band_rms_db.begin(),
                    std::max_element(summary.band_rms_db.begin(),
                                     summary.band_rms_db.end())));
            if (strongest != expected) {
                std::cerr << "centre " << kCenters[expected] << " Hz at "
                          << rate << " Hz sample rate selected band "
                          << strongest << " instead of " << expected << "\n";
                return 2;
            }
        }
    }

    // Relative prominence must be substantially invariant to a 12 dB gain
    // change. Absolute dBFS values are expected to move by 12 dB.
    for (double frequency : {50.0, 100.0, 200.0, 400.0}) {
        const auto loud = scan_sine(frequency, 0.5, 48000.0);
        const auto quiet = scan_sine(frequency, 0.1258925412, 48000.0);
        if (std::fabs((loud.integrated_rms_db - quiet.integrated_rms_db) - 12.0f) > 0.15f)
            return 3;
        for (std::size_t band = 0; band < 8; ++band) {
            if (std::fabs(loud.band_prominence_db[band] -
                          quiet.band_prominence_db[band]) > 0.15f) {
                std::cerr << "gain invariance failed at " << frequency
                          << " Hz, band " << band << "\n";
                return 4;
            }
        }
    }
    return 0;
}
