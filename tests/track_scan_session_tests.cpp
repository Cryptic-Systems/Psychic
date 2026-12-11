#include "core/track_scan_session.h"

#include <cmath>
#include <cstdio>
#include <limits>
#include <vector>

int main() {
    dsp::AdaptiveTrackScanSession scan;
    if (scan.snapshot().state != dsp::TrackScanState::Idle) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 1, __LINE__); return 1; } while (false);
    if (!scan.begin(10.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 2, __LINE__); return 2; } while (false);
    if (scan.begin(10.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 3, __LINE__); return 3; } while (false);
    if (!scan.add_block(-12.f, -1.f, -18.f, 4.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 4, __LINE__); return 4; } while (false);

    auto progress = scan.snapshot();
    if (progress.state != dsp::TrackScanState::Scanning ||
        progress.report_ready || std::fabs(progress.progress - 0.4f) > 0.001f)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 5, __LINE__); return 5; } while (false);
    if (scan.add_block(-12.f, -1.f, -18.f, 0.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 6, __LINE__); return 6; } while (false);

    if (!scan.add_block(-12.f, -1.f, -18.f, 6.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 7, __LINE__); return 7; } while (false);
    if (!scan.finalize()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 8, __LINE__); return 8; } while (false);
    if (scan.finalize()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 9, __LINE__); return 9; } while (false);

    const auto complete = scan.snapshot();
    if (complete.state != dsp::TrackScanState::Completed ||
        !complete.report_ready || complete.progress != 1.f)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 10, __LINE__); return 10; } while (false);
    if (std::fabs(complete.analysis.duration_seconds - 10.0) > 1.0e-6)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 11, __LINE__); return 11; } while (false);
    if (complete.intelligence.sufficient_data != true) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 12, __LINE__); return 12; } while (false);
    if (scan.add_block(-12.f, -1.f, -18.f, 1.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 13, __LINE__); return 13; } while (false);
    if (scan.cancel()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 14, __LINE__); return 14; } while (false);

    // Cancellation retains partial measurements but never publishes a report.
    if (!scan.begin(20.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 15, __LINE__); return 15; } while (false);
    if (!scan.add_block(-30.f, -12.f, -35.f, 2.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 16, __LINE__); return 16; } while (false);
    if (!scan.cancel()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 17, __LINE__); return 17; } while (false);
    const auto cancelled = scan.snapshot();
    if (cancelled.state != dsp::TrackScanState::Cancelled ||
        cancelled.report_ready || cancelled.progress > 0.101f ||
        std::fabs(cancelled.analysis.duration_seconds - 2.0) > 1.0e-6)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 18, __LINE__); return 18; } while (false);
    if (scan.add_block(-30.f, -12.f, -35.f, 1.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 19, __LINE__); return 19; } while (false);
    if (scan.finalize()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 20, __LINE__); return 20; } while (false);

    // Unknown duration is supported; progress is indeterminate until finalize.
    if (!scan.begin()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 21, __LINE__); return 21; } while (false);
    if (!scan.add_block(-30.f, -12.f, -35.f, 6.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 22, __LINE__); return 22; } while (false);
    if (scan.snapshot().progress != 0.f) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 23, __LINE__); return 23; } while (false);
    if (!scan.finalize()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 24, __LINE__); return 24; } while (false);
    if (scan.snapshot().progress != 1.f) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 25, __LINE__); return 25; } while (false);

    if (scan.begin(-1.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 26, __LINE__); return 26; } while (false);
    if (scan.begin(INFINITY)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 27, __LINE__); return 27; } while (false);

    // PCM ingestion computes stable full-band, peak, and low-frequency metrics.
    constexpr std::size_t frames = 48000;
    std::vector<float> stereo(frames * 2);
    for (std::size_t i = 0; i < frames; ++i) {
        const float sample = 0.25f * std::sin(
            2.0 * 3.14159265358979323846 * 60.0 *
            static_cast<double>(i) / 48000.0);
        stereo[i * 2] = sample;
        stereo[i * 2 + 1] = sample;
    }

    if (!scan.begin(1.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 28, __LINE__); return 28; } while (false);
    if (!scan.add_audio_block(stereo.data(), frames, 2, 48000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 29, __LINE__); return 29; } while (false);
    auto pcm_result = scan.snapshot();
    if (std::fabs(pcm_result.analysis.duration_seconds - 1.0) > 1.0e-6)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 30, __LINE__); return 30; } while (false);
    if (pcm_result.analysis.integrated_rms_db > -14.5f ||
        pcm_result.analysis.integrated_rms_db < -15.7f) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 31, __LINE__); return 31; } while (false);
    if (pcm_result.analysis.sample_peak_db > -11.5f ||
        pcm_result.analysis.sample_peak_db < -12.6f) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 32, __LINE__); return 32; } while (false);
    if (pcm_result.analysis.bass_prominence_db > 1.5f ||
        pcm_result.analysis.bass_prominence_db < -1.5f) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 33, __LINE__); return 33; } while (false);
    if (!scan.finalize()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 34, __LINE__); return 34; } while (false);
    if (std::fabs(pcm_result.analysis.spectral_confidence - 1.0f) > 0.001f)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 45, __LINE__); return 45; } while (false);
    if (pcm_result.analysis.band_rms_db[0] < -22.f ||
        pcm_result.analysis.band_rms_db[0] > -10.f) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 46, __LINE__); return 46; } while (false);
    for (float value : pcm_result.analysis.band_rms_db)
        if (!std::isfinite(value)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 47, __LINE__); return 47; } while (false);

    // A 3.2 kHz tone must be represented predominantly in the upper bands,
    // while the existing 100 Hz tone is represented in the low bands.
    std::vector<float> high_tone(frames * 2);
    for (std::size_t i = 0; i < frames; ++i) {
        const float sample = 1.2f * std::sin(
            2.0 * 3.14159265358979323846 * 3200.0 *
            static_cast<double>(i) / 48000.0);
        high_tone[i * 2] = sample;
        high_tone[i * 2 + 1] = sample;
    }
    if (!scan.begin(1.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 48, __LINE__); return 48; } while (false);
    if (!scan.add_audio_block(high_tone.data(), frames, 2, 48000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 49, __LINE__); return 49; } while (false);
    const auto high_result = scan.snapshot();
    if (high_result.analysis.band_rms_db[6] <
        high_result.analysis.band_rms_db[1] + 8.f) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 50, __LINE__); return 50; } while (false);
    if (high_result.analysis.sample_peak_safety_ceiling_db != -1.f ||
        high_result.analysis.required_sample_peak_reduction_db < 2.5f ||
        high_result.analysis.required_sample_peak_reduction_db > 2.7f)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 52, __LINE__); return 52; } while (false);
    if (!scan.finalize()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 51, __LINE__); return 51; } while (false);

    if (!scan.begin()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 35, __LINE__); return 35; } while (false);
    if (scan.add_audio_block(nullptr, frames, 2, 48000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 36, __LINE__); return 36; } while (false);
    if (scan.add_audio_block(stereo.data(), 0, 2, 48000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 37, __LINE__); return 37; } while (false);
    if (scan.add_audio_block(stereo.data(), frames, 9, 48000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 38, __LINE__); return 38; } while (false);
    if (scan.add_audio_block(stereo.data(), frames, 2, 1000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 39, __LINE__); return 39; } while (false);
    if (scan.add_audio_block(stereo.data(), frames, 2,
                             std::numeric_limits<double>::infinity())) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 40, __LINE__); return 40; } while (false);
    if (!scan.cancel()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 41, __LINE__); return 41; } while (false);

    // Non-finite samples are treated as silence rather than poisoning the scan.
    stereo[0] = std::numeric_limits<float>::quiet_NaN();
    if (!scan.begin()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 42, __LINE__); return 42; } while (false);
    if (!scan.add_audio_block(stereo.data(), frames, 2, 48000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 43, __LINE__); return 43; } while (false);
    const auto sanitized = scan.snapshot();
    if (!std::isfinite(sanitized.analysis.integrated_rms_db) ||
        !std::isfinite(sanitized.analysis.sample_peak_db)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 44, __LINE__); return 44; } while (false);

    // Sustained digital silence must not claim spectral coverage or require
    // peak reduction, even when a full-duration PCM scan completes.
    std::vector<float> silence(frames * 2, 0.0f);
    if (!scan.begin(1.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 53, __LINE__); return 53; } while (false);
    if (!scan.add_audio_block(silence.data(), frames, 2, 48000.0)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 54, __LINE__); return 54; } while (false);
    const auto silent_result = scan.snapshot();
    if (silent_result.analysis.spectral_confidence != 0.0f ||
        silent_result.analysis.required_sample_peak_reduction_db != 0.0f)
        do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 55, __LINE__); return 55; } while (false);
    for (float value : silent_result.analysis.band_rms_db)
        if (!std::isfinite(value)) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 56, __LINE__); return 56; } while (false);
    if (!scan.finalize()) do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 57, __LINE__); return 57; } while (false);
    do { std::fprintf(stderr, "track_scan_session_tests failure: code %d at line %d\\n", 0, __LINE__); return 0; } while (false);
}
