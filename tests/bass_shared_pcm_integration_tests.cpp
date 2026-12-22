#include "core/bass_character_intelligence.h"
#include "core/track_scan_session.h"

#include <cmath>
#include <cstddef>
#include <cstdio>
#include <vector>

static int fail(int code, const char* stage) {
    std::fprintf(stderr, "bass_shared_pcm_integration_tests: %s (code %d)\n",
                 stage, code);
    return code;
}

int main() {
    constexpr double sample_rate = 24000.0;
    constexpr std::size_t block_frames = 2400;
    constexpr std::size_t block_count = 100;
    constexpr double duration_seconds = 10.0;
    constexpr double frequency = 60.0;

    dsp::AdaptiveTrackScanSession scan;
    if (!scan.begin(duration_seconds)) return fail(1, "begin signal scan");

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
            return fail(2, "add signal PCM block");
    }
    if (!scan.finalize()) return fail(3, "finalize signal scan");

    const auto snapshot = scan.snapshot();
    if (!snapshot.report_ready ||
        snapshot.analysis.duration_seconds < 9.99 ||
        snapshot.analysis.active_seconds < 9.99 ||
        snapshot.analysis.spectral_confidence < 0.99f) {
        std::fprintf(stderr,
            "snapshot: ready=%d duration=%.12f active=%.12f spectral_confidence=%.9f\n",
            snapshot.report_ready ? 1 : 0, snapshot.analysis.duration_seconds,
            snapshot.analysis.active_seconds, snapshot.analysis.spectral_confidence);
        return fail(4, "signal scan summary contract");
    }

    const auto report =
        dsp::BassCharacterIntelligence::classify(snapshot.analysis);
    if (!report.sufficient_data ||
        report.character != dsp::BassCharacter::DeepSubDominant ||
        !std::isfinite(report.deep_band_prominence_db) ||
        !std::isfinite(report.upper_bass_prominence_db) ||
        !std::isfinite(report.spectral_separation_db) ||
        report.confidence <= 0.0f || report.confidence > 0.90f) {
        const auto& a = snapshot.analysis;
        std::fprintf(stderr,
            "summary: duration=%.12f active=%.12f spectral=%.9f crest_p90=%.6f high_crest=%.6f integrated=%.6f\n",
            a.duration_seconds, a.active_seconds, a.spectral_confidence,
            a.crest_p90_db, a.high_crest_seconds_ratio, a.integrated_rms_db);
        for (std::size_t i = 0; i < a.band_prominence_db.size(); ++i)
            std::fprintf(stderr, "band[%zu]: rms=%.6f prominence=%.6f\n",
                         i, a.band_rms_db[i], a.band_prominence_db[i]);
        std::fprintf(stderr,
            "bass report: sufficient=%d class=%u deep=%.6f upper=%.6f separation=%.6f confidence=%.6f crest=%.6f high_crest_ratio=%.6f\n",
            report.sufficient_data ? 1 : 0,
            static_cast<unsigned>(report.character),
            report.deep_band_prominence_db, report.upper_bass_prominence_db,
            report.spectral_separation_db, report.confidence,
            report.crest_p90_db, report.high_crest_seconds_ratio);
        return fail(5, "Bass classifier report expectation");
    }

    std::vector<float> silence(block_frames * 2, 0.0f);
    if (!scan.begin(duration_seconds)) return fail(6, "begin silence scan");
    for (std::size_t b = 0; b < block_count; ++b)
        if (!scan.add_audio_block(silence.data(), block_frames, 2, sample_rate))
            return fail(7, "add silence PCM block");
    if (!scan.finalize()) return fail(8, "finalize silence scan");
    const auto silent_report =
        dsp::BassCharacterIntelligence::classify(scan.snapshot().analysis);
    if (silent_report.sufficient_data ||
        silent_report.character != dsp::BassCharacter::Indeterminate) {
        std::fprintf(stderr,
            "silence report: sufficient=%d class=%u confidence=%.6f\n",
            silent_report.sufficient_data ? 1 : 0,
            static_cast<unsigned>(silent_report.character), silent_report.confidence);
        return fail(9, "silence must abstain");
    }

    return 0;
}
