#include "dsp_engine.h"

#include <cmath>
#include <cstdio>
#include <limits>
#include <vector>

static int fail(int n) {
    std::fprintf(stderr, "track_scan_c_api_tests failure at check %d\n", n);
    return n;
}

int main() {
    if (dsp_track_scan_begin(nullptr, 1.0) != DSP_ERR_INVALID_ARG ||
        dsp_track_scan_finalize(nullptr) != DSP_ERR_INVALID_ARG ||
        dsp_track_scan_cancel(nullptr) != DSP_ERR_INVALID_ARG ||
        dsp_track_scan_get_snapshot(nullptr, nullptr) != DSP_ERR_INVALID_ARG)
        return fail(1);

    DspTrackScanSession* scan = dsp_track_scan_create();
    if (!scan) return fail(2);
    DspTrackScanSnapshot snapshot{};
    if (dsp_track_scan_get_snapshot(scan, &snapshot) != DSP_OK ||
        snapshot.state != DSP_TRACK_SCAN_IDLE || snapshot.report_ready)
        return fail(3);
    if (dsp_track_scan_begin(scan, std::numeric_limits<double>::quiet_NaN()) !=
        DSP_ERR_INVALID_ARG) return fail(4);
    if (dsp_track_scan_begin(scan, 6.0) != DSP_OK) return fail(5);
    if (dsp_track_scan_begin(scan, 6.0) != DSP_ERR_INVALID_ARG) return fail(6);

    constexpr int channels = 2;
    constexpr int block_frames = 512;
    constexpr int total_frames = 48000 * 6;
    std::vector<float> block(block_frames * channels);
    int processed = 0;
    while (processed < total_frames) {
        const int frames = (processed + block_frames <= total_frames)
            ? block_frames : total_frames - processed;
        for (int i = 0; i < frames; ++i) {
            const double t = static_cast<double>(processed + i) / 48000.0;
            const float x = static_cast<float>(
                0.10 * std::sin(2.0 * 3.14159265358979323846 * 440.0 * t) +
                0.035 * std::sin(2.0 * 3.14159265358979323846 * 1200.0 * t) +
                0.012 * std::sin(2.0 * 3.14159265358979323846 * 5000.0 * t));
            block[i * 2] = x;
            block[i * 2 + 1] = x;
        }
        if (dsp_track_scan_add_audio_block(
                scan, block.data(), static_cast<size_t>(frames),
                channels, 48000.0) != DSP_OK) {
            dsp_track_scan_destroy(scan);
            return fail(7);
        }
        processed += frames;
    }

    if (dsp_track_scan_get_snapshot(scan, &snapshot) != DSP_OK ||
        snapshot.state != DSP_TRACK_SCAN_SCANNING ||
        snapshot.report_ready || snapshot.progress < 0.99f ||
        snapshot.analysis.duration_seconds < 5.99)
        return fail(8);

    if (dsp_track_scan_finalize(scan) != DSP_OK ||
        dsp_track_scan_finalize(scan) != DSP_ERR_INVALID_ARG)
        return fail(9);
    if (dsp_track_scan_get_snapshot(scan, &snapshot) != DSP_OK ||
        snapshot.state != DSP_TRACK_SCAN_COMPLETED ||
        !snapshot.report_ready || snapshot.progress != 1.f)
        return fail(10);
    if (snapshot.analysis.duration_seconds < 5.99 ||
        snapshot.analysis.active_seconds < 5.0 ||
        snapshot.analysis.spectral_confidence < 0.99f ||
        snapshot.analysis.true_peak_confidence < 0.79f ||
        snapshot.analysis.required_output_reduction_db < 0.f)
        return fail(11);
    if (!snapshot.intelligence.sufficient_data ||
        snapshot.intelligence.finding_count > 6 ||
        snapshot.intelligence.recommendation_count > 6)
        return fail(12);
    if (dsp_track_scan_add_audio_block(
            scan, block.data(), block_frames, channels, 48000.0) !=
        DSP_ERR_INVALID_ARG) return fail(13);

    if (dsp_track_scan_begin(scan, 0.0) != DSP_OK ||
        dsp_track_scan_cancel(scan) != DSP_OK)
        return fail(14);
    if (dsp_track_scan_get_snapshot(scan, &snapshot) != DSP_OK ||
        snapshot.state != DSP_TRACK_SCAN_CANCELLED || snapshot.report_ready ||
        snapshot.intelligence.sufficient_data)
        return fail(15);
    if (dsp_track_scan_finalize(scan) != DSP_ERR_INVALID_ARG ||
        dsp_track_scan_cancel(scan) != DSP_ERR_INVALID_ARG)
        return fail(16);

    if (dsp_track_scan_begin(scan, 0.0) != DSP_OK ||
        dsp_track_scan_add_block(scan, -20.f, -1.f, -30.f, 1.0, 0, 0.f) != DSP_OK ||
        dsp_track_scan_get_snapshot(scan, &snapshot) != DSP_OK ||
        snapshot.analysis.duration_seconds < 0.99)
        return fail(17);

    dsp_track_scan_destroy(scan);
    return 0;
}
