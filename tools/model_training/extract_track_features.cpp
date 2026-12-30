#include "track_content_features.h"
#include "bass_character_intelligence.h"
#include "track_scan_session.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

namespace {
uint16_t u16(const unsigned char* p) { return static_cast<uint16_t>(p[0] | (p[1] << 8)); }
uint32_t u32(const unsigned char* p) {
    return static_cast<uint32_t>(p[0]) | (static_cast<uint32_t>(p[1]) << 8) |
           (static_cast<uint32_t>(p[2]) << 16) | (static_cast<uint32_t>(p[3]) << 24);
}
bool read_exact(std::ifstream& in, unsigned char* p, std::size_t n) {
    in.read(reinterpret_cast<char*>(p), static_cast<std::streamsize>(n));
    return static_cast<std::size_t>(in.gcount()) == n;
}
float decode(const unsigned char* p, uint16_t format, uint16_t bits) {
    if (format == 3 && bits == 32) {
        float value = 0.f;
        std::memcpy(&value, p, sizeof(value));
        return std::isfinite(value) ? std::max(-1.f, std::min(1.f, value)) : 0.f;
    }
    if (format != 1) return 0.f;
    if (bits == 16) {
        const int16_t value = static_cast<int16_t>(u16(p));
        return static_cast<float>(value) / 32768.f;
    }
    if (bits == 24) {
        int32_t value = static_cast<int32_t>(p[0] | (p[1] << 8) | (p[2] << 16));
        if (value & 0x800000) value |= ~0xffffff;
        return static_cast<float>(value) / 8388608.f;
    }
    if (bits == 32) {
        const int32_t value = static_cast<int32_t>(u32(p));
        return static_cast<float>(static_cast<double>(value) / 2147483648.0);
    }
    return 0.f;
}
bool extract(const std::string& path, dsp::TrackContentFeatureVector& features, dsp::TrackContentFeatureVectorV2& features_v2, dsp::BassCharacterReport& heuristic, std::string& error) {
    std::ifstream in(path, std::ios::binary);
    if (!in) { error = "cannot open WAV"; return false; }
    unsigned char riff[12];
    if (!read_exact(in, riff, sizeof(riff)) ||
        std::memcmp(riff, "RIFF", 4) != 0 || std::memcmp(riff + 8, "WAVE", 4) != 0) {
        error = "missing RIFF/WAVE header"; return false;
    }
    uint16_t format = 0, channels = 0, bits = 0, block_align = 0;
    uint32_t sample_rate = 0, data_size = 0;
    std::streampos data_start = std::streampos(-1);
    while (in && data_start == std::streampos(-1)) {
        unsigned char chunk[8];
        if (!read_exact(in, chunk, sizeof(chunk))) break;
        const uint32_t size = u32(chunk + 4);
        if (std::memcmp(chunk, "fmt ", 4) == 0) {
            if (size < 16 || size > 4096) { error = "invalid fmt chunk size"; return false; }
            std::vector<unsigned char> fmt(size);
            if (!read_exact(in, fmt.data(), size)) { error = "truncated fmt chunk"; return false; }
            format = u16(fmt.data());
            channels = u16(fmt.data() + 2);
            sample_rate = u32(fmt.data() + 4);
            block_align = u16(fmt.data() + 12);
            bits = u16(fmt.data() + 14);
            if (format == 0xfffe && size >= 40) format = u16(fmt.data() + 24);
        } else if (std::memcmp(chunk, "data", 4) == 0) {
            data_size = size;
            data_start = in.tellg();
            break;
        } else {
            in.seekg(static_cast<std::streamoff>(size + (size & 1U)), std::ios::cur);
        }
    }
    if (data_start == std::streampos(-1)) { error = "missing data chunk"; return false; }
    if (channels == 0 || channels > 8) { error = "unsupported channel count: " + std::to_string(channels); return false; }
    if (sample_rate < 8000 || sample_rate > 384000) { error = "unsupported sample rate: " + std::to_string(sample_rate); return false; }
    if (!((format == 1 && (bits == 16 || bits == 24 || bits == 32)) || (format == 3 && bits == 32))) { error = "unsupported WAV format/bits: " + std::to_string(format) + "/" + std::to_string(bits); return false; }
    if (block_align != channels * (bits / 8) || block_align == 0) { error = "invalid block alignment"; return false; }
    if (data_size < block_align || data_size % block_align != 0) { error = "invalid data chunk size: " + std::to_string(data_size); return false; }
    const std::size_t total_frames = data_size / block_align;
    dsp::AdaptiveTrackScanSession scan;
    if (!scan.begin(static_cast<double>(total_frames) / sample_rate)) return false;
    constexpr std::size_t kFrames = 4096;
    std::vector<unsigned char> bytes(kFrames * block_align);
    std::vector<float> pcm(kFrames * channels);
    std::size_t remaining = total_frames;
    while (remaining > 0) {
        const std::size_t frames = std::min(kFrames, remaining);
        const std::size_t byte_count = frames * block_align;
        if (!read_exact(in, bytes.data(), byte_count)) return false;
        for (std::size_t i = 0; i < frames * channels; ++i)
            pcm[i] = decode(bytes.data() + i * (bits / 8), format, bits);
        if (!scan.add_audio_block(pcm.data(), frames, channels, sample_rate)) { error = "Psychic scan rejected PCM block (frames=" + std::to_string(frames) + ", channels=" + std::to_string(channels) + ", rate=" + std::to_string(sample_rate) + ")"; return false; }
        remaining -= frames;
    }
    if (!scan.finalize()) { error = "Psychic scan finalization failed"; return false; }
    const auto snapshot = scan.snapshot();
    if (!snapshot.report_ready) { error = "Psychic analysis report not ready after " + std::to_string(total_frames) + " frames"; return false; }
    features = dsp::TrackContentFeatureExtractor::extract(snapshot.analysis);
    features_v2 = dsp::TrackContentFeatureExtractorV2::extract(snapshot.analysis);
    heuristic = dsp::BassCharacterIntelligence::classify(snapshot.analysis);
    if (!features.valid) {
        const auto& a = snapshot.analysis;
        if (!std::isfinite(a.duration_seconds) || a.duration_seconds < 5.0) {
            error = "INELIGIBLE_AUDIO:duration_below_5_seconds";
            return false;
        }
        if (!std::isfinite(a.active_seconds) || a.active_seconds < 3.0) {
            error = "INELIGIBLE_AUDIO:active_audio_below_3_seconds";
            return false;
        }
        error = "feature validation rejected analysis (duration_s=" + std::to_string(a.duration_seconds) +
            ", active_s=" + std::to_string(a.active_seconds) +
            ", spectral_confidence=" + std::to_string(a.spectral_confidence) +
            ", bass_prominence_db=" + std::to_string(a.bass_prominence_db) +
            ", crest_p90_db=" + std::to_string(a.crest_p90_db) +
            ", high_crest_ratio=" + std::to_string(a.high_crest_seconds_ratio) +
            ", loudness_range_db=" + std::to_string(a.loudness_range_db) +
            ", true_peak_confidence=" + std::to_string(a.true_peak_confidence) +
            ", required_output_reduction_db=" + std::to_string(a.required_output_reduction_db) +
            ", transition_s=" + std::to_string(a.transition_seconds) + ")";
        return false;
    }
    return true;
}
} // namespace

int main(int argc, char** argv) {
    if (argc != 2 && argc != 4) {
        std::cerr << "usage: psychic_extract_track_features input.wav\n";
        return 2;
    }
    uint32_t schema_version = 1;
    if (argc == 4) {
        if (std::string(argv[2]) != "--schema-version" ||
            (std::string(argv[3]) != "1" && std::string(argv[3]) != "2")) {
            std::cerr << "schema version must be 1 or 2\\n";
            return 2;
        }
        schema_version = static_cast<uint32_t>(argv[3][0] - '0');
    }
    dsp::TrackContentFeatureVector features{};
    dsp::TrackContentFeatureVectorV2 features_v2{};
    dsp::BassCharacterReport heuristic{};
    std::string error;
    if (!extract(argv[1], features, features_v2, heuristic, error) ||
        (schema_version == 2 && !features_v2.valid)) {
        std::cerr << "WAV feature extraction failed: " << error << "; file=" << argv[1] << "\n";
        return 1;
    }
    const char* heuristic_label = "indeterminate";
    switch (heuristic.character) {
        case dsp::BassCharacter::DeepSubDominant: heuristic_label = "deep_sub_dominant"; break;
        case dsp::BassCharacter::UpperBassDominant: heuristic_label = "upper_bass_dominant"; break;
        case dsp::BassCharacter::TransientWeighted: heuristic_label = "transient_weighted"; break;
        case dsp::BassCharacter::BroadOrBalanced: heuristic_label = "broad_or_balanced"; break;
        case dsp::BassCharacter::Indeterminate: break;
    }
    std::cout.precision(9);
    std::cout << "{\\"feature_schema_version\\":" << schema_version << ",\\"features\\":[";
    const std::size_t feature_count = schema_version == 2 ? features_v2.values.size() : features.values.size();
    for (std::size_t i = 0; i < feature_count; ++i) {
        if (i) std::cout << ",";
        std::cout << (schema_version == 2 ? features_v2.values[i] : features.values[i]);
    }
    std::cout << "],\\"heuristic\\":{\\"label\\":\\"" << heuristic_label
              << "\\",\\"confidence\\":" << heuristic.confidence << "}}\\n";
    return 0;
}
