// Host-only PCM16 WAV bridge for the shared-scene integration runner.
// Reads the exact temporary WAV artifact, then reuses the existing Bass scan
// session and classifier. This executable is not part of the real-time path.
#include "core/bass_character_intelligence.h"
#include "core/track_scan_session.h"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

namespace {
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
bool tag(const std::vector<uint8_t>& b, std::size_t p, const char* value) {
    return p + 4 <= b.size() && b[p] == value[0] && b[p + 1] == value[1] &&
           b[p + 2] == value[2] && b[p + 3] == value[3];
}
int fail(const char* message) {
    std::cerr << "bass_shared_wav_bridge: " << message << "\n";
    return 2;
}
}

int main(int argc, char** argv) {
    if (argc != 2) return fail("usage: bass_shared_wav_bridge <pcm16-wav-path>");
    std::ifstream input(argv[1], std::ios::binary | std::ios::ate);
    if (!input) return fail("cannot open WAV");
    const auto end = input.tellg();
    constexpr std::streamoff kMaximumBytes = 512LL * 1024LL * 1024LL;
    if (end < 12 || end > kMaximumBytes) return fail("WAV size outside supported bounds");
    std::vector<uint8_t> bytes(static_cast<std::size_t>(end));
    input.seekg(0);
    if (!input.read(reinterpret_cast<char*>(bytes.data()), static_cast<std::streamsize>(end)))
        return fail("truncated WAV read");
    if (!tag(bytes, 0, "RIFF") || !tag(bytes, 8, "WAVE"))
        return fail("not a RIFF/WAVE file");
    const uint64_t riff_end = static_cast<uint64_t>(u32(bytes, 4)) + 8ULL;
    if (riff_end != bytes.size()) return fail("RIFF length does not match file length");

    bool have_format = false, have_data = false;
    uint16_t format = 0, channels = 0, bits = 0, block_align = 0;
    uint32_t sample_rate = 0;
    std::size_t data_offset = 0, data_size = 0;
    std::size_t cursor = 12;
    while (cursor + 8 <= bytes.size()) {
        const uint32_t chunk_size = u32(bytes, cursor + 4);
        const std::size_t payload = cursor + 8;
        if (static_cast<uint64_t>(payload) + chunk_size > bytes.size())
            return fail("WAV chunk exceeds file bounds");
        if (tag(bytes, cursor, "fmt ")) {
            if (have_format || chunk_size < 16) return fail("invalid or duplicate fmt chunk");
            format = u16(bytes, payload);
            channels = u16(bytes, payload + 2);
            sample_rate = u32(bytes, payload + 4);
            block_align = u16(bytes, payload + 12);
            bits = u16(bytes, payload + 14);
            have_format = true;
        } else if (tag(bytes, cursor, "data")) {
            if (have_data) return fail("multiple data chunks are unsupported");
            data_offset = payload;
            data_size = chunk_size;
            have_data = true;
        }
        const uint64_t next = static_cast<uint64_t>(payload) + chunk_size +
                              (chunk_size & 1U);
        if (next > bytes.size()) return fail("invalid WAV chunk padding");
        cursor = static_cast<std::size_t>(next);
    }
    if (cursor != bytes.size() || !have_format || !have_data)
        return fail("missing fmt/data chunk or malformed chunk table");
    if (format != 1 || bits != 16) return fail("only integer PCM16 is supported");
    if (channels == 0 || channels > 8 || sample_rate < 8000 ||
        sample_rate > 384000) return fail("unsupported channel count or sample rate");
    const uint32_t expected_align = static_cast<uint32_t>(channels) * 2U;
    if (block_align != expected_align || data_size == 0 ||
        data_size % block_align != 0)
        return fail("invalid PCM block alignment or data length");

    const std::size_t total_frames = data_size / block_align;
    const double duration = static_cast<double>(total_frames) / sample_rate;
    dsp::AdaptiveTrackScanSession scan;
    if (!scan.begin(duration)) return fail("Bass scan begin failed");

    constexpr std::size_t kBlockFrames = 1024;
    std::vector<float> pcm(kBlockFrames * channels);
    std::size_t offset_frames = 0, observations = 0;
    while (offset_frames < total_frames) {
        const std::size_t frames = std::min(kBlockFrames, total_frames - offset_frames);
        const std::size_t sample_offset = data_offset + offset_frames * block_align;
        for (std::size_t i = 0; i < frames * channels; ++i) {
            const std::size_t p = sample_offset + i * 2;
            const uint16_t raw = u16(bytes, p);
            const int32_t sample = raw < 0x8000U
                ? static_cast<int32_t>(raw)
                : static_cast<int32_t>(raw) - 65536;
            pcm[i] = static_cast<float>(sample) / 32768.0f;
        }
        if (!scan.add_audio_block(pcm.data(), frames, channels, sample_rate))
            return fail("Bass scan rejected PCM block");
        offset_frames += frames;
        ++observations;
    }
    if (!scan.finalize()) return fail("Bass scan finalize failed");
    const auto snapshot = scan.snapshot();
    const auto report = dsp::BassCharacterIntelligence::classify(snapshot.analysis);

    std::cout.precision(9);
    std::cout << "{\"sufficient_data\":" << (report.sufficient_data ? "true" : "false")
              << ",\"character\":" << static_cast<uint32_t>(report.character)
              << ",\"deep_band_prominence_db\":" << report.deep_band_prominence_db
              << ",\"upper_bass_prominence_db\":" << report.upper_bass_prominence_db
              << ",\"spectral_separation_db\":" << report.spectral_separation_db
              << ",\"crest_p90_db\":" << report.crest_p90_db
              << ",\"high_crest_seconds_ratio\":" << report.high_crest_seconds_ratio
              << ",\"observations\":" << observations
              << ",\"coverage\":"
              << (duration > 0.0 ? std::min(1.0, std::max(0.0,\n                  snapshot.analysis.duration_seconds / duration)) : 0.0)
              << ",\"sample_rate_hz\":" << sample_rate
              << ",\"channels\":" << channels
              << ",\"duration_seconds\":" << duration << "}\n";
    return 0;
}
