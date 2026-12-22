#include "core/bass_character_intelligence.h"
#include "core/track_scan_session.h"

#include <cmath>
#include <cstddef>
#include <vector>

int main() {
    constexpr double sample_rate = 24000.0;
    constexpr std::size_t block_frames = 2400; // 100 ms
    constexpr std::size_t block_count = 80;    // 8 seconds
    constexpr double frequency = 60.0;

    dsp::AdaptiveTrackScanSession scan;
    if (!scan.begin(8.0)) return 1;

    std::vector<float> block(block_frames * 2);
    std::size_t absolute_frame = 0;
    for (std::size_t b = 0; b < block_count; ++b) {
        for (std::size_t i = 0; i < block_frames; ++i, ++absolute_frame) {
            const float sample = 0.35f * static_cast<float>(std::sin(
                2.0 * 3.14159265358979323846 * frequency *
                static_cast<double>(absolute_frame) / sample_rate));
            block[i * 2] = sample;
            block[i * 2 + 1] = sample;
        }
        if (!scan.add_audio_block(block.data(), block_frames, 2, sample_rate))
            return 2;
    }
    if (!scan.finalize()) return 3;

    const auto snapshot = scan.snapshot();
    if (!snapshot.report_ready ||
        snapshot.analysis.duration_seconds < 7.99 ||
        snapshot.analysis.active_seconds < 7.99 ||
        snapshot.analysis.spectral_confidence < 0.99f)
        return 4;

    // Exercise the real PCM -> TrackAnalysisSummary -> Bass classifier path.
    const auto report =
        dsp::BassCharacterIntelligence::classify(snapshot.analysis);
    if (!report.sufficient_data ||
        report.character != dsp::BassCharacter::DeepSubDominant ||
        !std::isfinite(report.deep_band_prominence_db) ||
        !std::isfinite(report.upper_bass_prominence_db) ||
        !std::isfinite(report.spectral_separation_db) ||
        report.confidence <= 0.0f || report.confidence > 0.90f)
        return 5;

    // A completed silent scan must not manufacture Bass evidence.
    std::vector<float> silence(block_frames * 2, 0.0f);
    if (!scan.begin(8.0)) return 6;
    for (std::size_t b = 0; b < block_count; ++b)
        if (!scan.add_audio_block(silence.data(), block_frames, 2, sample_rate))
            return 7;
    if (!scan.finalize()) return 8;
    const auto silent_report =
        dsp::BassCharacterIntelligence::classify(scan.snapshot().analysis);
    if (silent_report.sufficient_data ||
        silent_report.character != dsp::BassCharacter::Indeterminate)
        return 9;

    return 0;
}
