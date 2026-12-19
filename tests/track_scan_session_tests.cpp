#include "core/track_scan_session.h"

#include <cmath>
#include <cstdio>
#include <limits>
#include <vector>

int main() {
    dsp::AdaptiveTrackScanSession scan;
    if (scan.snapshot().state != dsp::TrackScanState::Idle) return 1;
    if (!scan.begin(10.0)) return 2;
    if (scan.begin(10.0)) return 3;
    if (!scan.add_block(-12.f, -1.f, -18.f, 4.0)) return 4;

    auto progress = scan.snapshot();
    if (progress.state != dsp::TrackScanState::Scanning ||
        progress.report_ready || std::fabs(progress.progress - 0.4f) > 0.001f)
        return 5;
    if (scan.add_block(-12.f, -1.f, -18.f, 0.0)) return 6;

    if (!scan.add_block(-12.f, -1.f, -18.f, 6.0)) return 7;
    if (!scan.finalize()) return 8;
    if (scan.finalize()) return 9;

    const auto complete = scan.snapshot();
    if (complete.state != dsp::TrackScanState::Completed ||
        !complete.report_ready || complete.progress != 1.f)
        return 10;
    if (std::fabs(complete.analysis.duration_seconds - 10.0) > 1.0e-6)
        return 11;
    if (complete.intelligence.sufficient_data != true) return 12;
    if (scan.add_block(-12.f, -1.f, -18.f, 1.0)) return 13;
    if (scan.cancel()) return 14;

    // Cancellation retains partial measurements but never publishes a report.
    if (!scan.begin(20.0)) return 15;
    if (!scan.add_block(-30.f, -12.f, -35.f, 2.0)) return 16;
    if (!scan.cancel()) return 17;
    const auto cancelled = scan.snapshot();
    if (cancelled.state != dsp::TrackScanState::Cancelled ||
        cancelled.report_ready || cancelled.progress > 0.101f ||
        std::fabs(cancelled.analysis.duration_seconds - 2.0) > 1.0e-6)
        return 18;
    if (scan.add_block(-30.f, -12.f, -35.f, 1.0)) return 19;
    if (scan.finalize()) return 20;

    // Unknown duration is supported; progress is indeterminate until finalize.
    if (!scan.begin()) return 21;
    if (!scan.add_block(-30.f, -12.f, -35.f, 6.0)) return 22;
    if (scan.snapshot().progress != 0.f) return 23;
    if (!scan.finalize()) return 24;
    if (scan.snapshot().progress != 1.f) return 25;

    if (scan.begin(-1.0)) return 26;
    if (scan.begin(INFINITY)) return 27;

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

    if (!scan.begin(1.0)) return 28;
    if (!scan.add_audio_block(stereo.data(), frames, 2, 48000.0)) return 29;
    auto pcm_result = scan.snapshot();
    if (std::fabs(pcm_result.analysis.duration_seconds - 1.0) > 1.0e-6)
        return 30;
    if (pcm_result.analysis.integrated_rms_db > -14.5f ||
        pcm_result.analysis.integrated_rms_db < -15.7f) return 31;
    if (pcm_result.analysis.sample_peak_db > -11.5f ||
        pcm_result.analysis.sample_peak_db < -12.6f) return 32;
    if (pcm_result.analysis.bass_prominence_db > 1.5f ||
        pcm_result.analysis.bass_prominence_db < -1.5f) return 33;
    if (!scan.finalize()) return 34;
    if (std::fabs(pcm_result.analysis.spectral_confidence - 1.0f) > 0.001f)
        return 45;
    if (pcm_result.analysis.band_rms_db[0] < -22.f ||
        pcm_result.analysis.band_rms_db[0] > -10.f) return 46;
    for (float value : pcm_result.analysis.band_rms_db)
        if (!std::isfinite(value)) return 47;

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
    if (!scan.begin(1.0)) return 48;
    if (!scan.add_audio_block(high_tone.data(), frames, 2, 48000.0)) return 49;
    const auto high_result = scan.snapshot();
    if (high_result.analysis.band_rms_db[6] <
        high_result.analysis.band_rms_db[1] + 8.f) return 50;
    if (high_result.analysis.sample_peak_safety_ceiling_db != -1.f ||
        high_result.analysis.required_sample_peak_reduction_db < 2.5f ||
        high_result.analysis.required_sample_peak_reduction_db > 2.7f)
        return 52;
    if (high_result.analysis.true_peak_db + 1.0e-4f <
        high_result.analysis.sample_peak_db ||
        high_result.analysis.required_true_peak_reduction_db + 1.0e-4f <
        high_result.analysis.required_sample_peak_reduction_db ||
        high_result.analysis.required_output_reduction_db + 1.0e-4f <
        high_result.analysis.required_true_peak_reduction_db)
        return 59;
    if (high_result.analysis.true_peak_confidence < 0.75f ||
        high_result.analysis.true_peak_confidence > 0.85f)
        return 66;
    if (!scan.finalize()) return 51;

    // A phase-offset 8 kHz sine has inter-sample peaks above its sampled
    // maximum. Split the stream to verify history crosses decoder blocks.
    std::vector<float> intersample_tone(frames * 2);
    for (std::size_t i = 0; i < frames; ++i) {
        const float sample = 1.2f * std::sin(
            2.0 * 3.14159265358979323846 * 8000.0 *
            static_cast<double>(i) / 48000.0);
        intersample_tone[i * 2] = sample;
        intersample_tone[i * 2 + 1] = sample;
    }
    if (!scan.begin(1.0)) return 60;
    if (!scan.add_audio_block(intersample_tone.data(), frames / 2, 2, 48000.0))
        return 61;
    if (!scan.add_audio_block(intersample_tone.data() + frames, frames / 2, 2, 48000.0))
        return 62;
    const auto intersample_result = scan.snapshot();
    if (intersample_result.analysis.true_peak_db <
        intersample_result.analysis.sample_peak_db + 0.5f)
        return 63;
    if (intersample_result.analysis.required_true_peak_reduction_db <=
        intersample_result.analysis.required_sample_peak_reduction_db)
        return 64;
    if (!scan.finalize()) return 65;

    if (!scan.begin()) return 35;
    if (scan.add_audio_block(nullptr, frames, 2, 48000.0)) return 36;
    if (scan.add_audio_block(stereo.data(), 0, 2, 48000.0)) return 37;
    if (scan.add_audio_block(stereo.data(), frames, 9, 48000.0)) return 38;
    if (scan.add_audio_block(stereo.data(), frames, 2, 1000.0)) return 39;
    if (scan.add_audio_block(stereo.data(), frames, 2,
                             std::numeric_limits<double>::infinity())) return 40;
    if (!scan.cancel()) return 41;

    // Non-finite samples are treated as silence rather than poisoning the scan.
    stereo[0] = std::numeric_limits<float>::quiet_NaN();
    if (!scan.begin()) return 42;
    if (!scan.add_audio_block(stereo.data(), frames, 2, 48000.0)) return 43;
    const auto sanitized = scan.snapshot();
    if (!std::isfinite(sanitized.analysis.integrated_rms_db) ||
        !std::isfinite(sanitized.analysis.sample_peak_db)) return 44;
    if (!scan.finalize()) return 58;

    // Sustained digital silence must not claim spectral coverage or require
    // peak reduction, even when a full-duration PCM scan completes.
    std::vector<float> silence(frames * 2, 0.0f);
    if (!scan.begin(1.0)) return 53;
    if (!scan.add_audio_block(silence.data(), frames, 2, 48000.0)) return 54;
    const auto silent_result = scan.snapshot();
    if (silent_result.analysis.spectral_confidence != 0.0f ||
        silent_result.analysis.required_sample_peak_reduction_db != 0.0f)
        return 55;
    for (float value : silent_result.analysis.band_rms_db)
        if (!std::isfinite(value)) return 56;
    if (!scan.finalize()) return 57;

    // PCM-derived structural cues must reach the completed intelligence report.
    constexpr std::size_t section_frames = 12000; // 250 ms at 48 kHz
    std::vector<float> section_block(section_frames * 2);
    if (!scan.begin(6.0)) return 67;
    const auto feed_section = [&](double frequency, float amplitude,
                                  std::size_t block_index) {
        for (std::size_t i = 0; i < section_frames; ++i) {
            const double sample_index =
                static_cast<double>(block_index * section_frames + i);
            const float sample = amplitude * static_cast<float>(std::sin(
                2.0 * 3.14159265358979323846 * frequency *
                sample_index / 48000.0));
            section_block[i * 2] = sample;
            section_block[i * 2 + 1] = sample;
        }
        return scan.add_audio_block(section_block.data(), section_frames,
                                    2, 48000.0);
    };
    for (std::size_t i = 0; i < 8; ++i)
        if (!feed_section(100.0, 0.10f, i)) return 68;
    for (std::size_t i = 8; i < 16; ++i)
        if (!feed_section(3200.0, 0.30f, i)) return 69;
    for (std::size_t i = 16; i < 24; ++i)
        if (!feed_section(100.0, 0.08f, i)) return 70;
    if (!scan.finalize()) return 71;
    const auto section_result = scan.snapshot();
    bool section_variable = false;
    for (std::size_t i = 0; i < section_result.intelligence.finding_count; ++i)
        if (section_result.intelligence.findings[i].trait ==
            dsp::TrackTrait::SectionVariable) section_variable = true;
    if (!section_result.intelligence.sufficient_data || !section_variable) {
        std::fprintf(stderr, "section cue integration: sufficient=%d findings=%zu transition_seconds=%.3f active=%.3f\n",
            section_result.intelligence.sufficient_data ? 1 : 0,
            section_result.intelligence.finding_count,
            section_result.analysis.transition_seconds,
            section_result.analysis.active_seconds);
        return 72;
    }
    return 0;
}
