#include "dsp_engine.h"

#include <algorithm>
#include <cassert>
#include <cmath>
#include <limits>
#include <vector>

int main() {
    DspBassCharacterModel model{};
    model.model_schema_version = DSP_BASS_MODEL_SCHEMA_VERSION;
    model.feature_schema_version = DSP_BASS_FEATURE_SCHEMA_VERSION;
    model.feature_count = DSP_BASS_MODEL_FEATURE_COUNT;
    model.class_count = 2;
    model.class_ids[0] = DSP_BASS_CHARACTER_DEEP_SUB_DOMINANT;
    model.class_ids[1] = DSP_BASS_CHARACTER_TRANSIENT_WEIGHTED;
    model.biases[0] = 3.0f;
    model.biases[1] = 0.0f;
    model.temperature = 1.0f;
    model.global_minimum_probability = 0.50f;
    model.class_minimum_probability[0] = 0.90f;
    model.class_minimum_probability[1] = 0.95f;

    float features[DSP_BASS_MODEL_FEATURE_COUNT]{};
    DspBassCharacterModelDecision decision{};
    assert(dsp_bass_character_model_predict(&model, features, &decision) == DSP_OK);
    assert(decision.valid == 1);
    assert(decision.accepted == 1);
    assert(decision.character == DSP_BASS_CHARACTER_DEEP_SUB_DOMINANT);
    assert(std::isfinite(decision.confidence));
    assert(decision.confidence > 0.90f);

    // A stricter per-class threshold abstains without rewriting the raw class.
    model.class_minimum_probability[0] = 0.99f;
    assert(dsp_bass_character_model_predict(&model, features, &decision) == DSP_OK);
    assert(decision.valid == 1);
    assert(decision.accepted == 0);
    assert(decision.character == DSP_BASS_CHARACTER_DEEP_SUB_DOMINANT);

    // Wrong artifact schema, duplicate classes, and invalid features fail closed.
    model.model_schema_version = 1;
    assert(dsp_bass_character_model_predict(&model, features, &decision) == DSP_ERR_INVALID_ARG);
    model.model_schema_version = DSP_BASS_MODEL_SCHEMA_VERSION;
    model.class_ids[1] = model.class_ids[0];
    assert(dsp_bass_character_model_predict(&model, features, &decision) == DSP_ERR_INVALID_ARG);
    model.class_ids[1] = DSP_BASS_CHARACTER_TRANSIENT_WEIGHTED;
    features[3] = std::numeric_limits<float>::quiet_NaN();
    assert(dsp_bass_character_model_predict(&model, features, &decision) == DSP_ERR_INVALID_ARG);
    assert(dsp_bass_character_model_predict(nullptr, features, &decision) == DSP_ERR_INVALID_ARG);
    assert(dsp_bass_character_model_predict(&model, nullptr, &decision) == DSP_ERR_INVALID_ARG);
    assert(dsp_bass_character_model_predict(&model, features, nullptr) == DSP_ERR_INVALID_ARG);
    // The additive 23-feature C ABI accepts only an explicit schema-v2 vector.
    DspBassCharacterModelV2 model_v2{};
    model_v2.model_schema_version = DSP_BASS_MODEL_SCHEMA_VERSION;
    model_v2.feature_schema_version = DSP_BASS_FEATURE_SCHEMA_VERSION_V2;
    model_v2.feature_count = DSP_BASS_MODEL_FEATURE_COUNT_V2;
    model_v2.class_count = 2;
    model_v2.class_ids[0] = DSP_BASS_CHARACTER_DEEP_SUB_DOMINANT;
    model_v2.class_ids[1] = DSP_BASS_CHARACTER_TRANSIENT_WEIGHTED;
    model_v2.biases[0] = 3.0f;
    model_v2.temperature = 1.0f;
    model_v2.global_minimum_probability = 0.50f;
    float features_v2[DSP_BASS_MODEL_FEATURE_COUNT_V2]{};
    assert(dsp_bass_character_model_predict_v2(
        &model_v2, features_v2, &decision) == DSP_OK);
    assert(decision.valid == 1 && decision.accepted == 1);
    assert(decision.character == DSP_BASS_CHARACTER_DEEP_SUB_DOMINANT);
    model_v2.feature_count = DSP_BASS_MODEL_FEATURE_COUNT;
    assert(dsp_bass_character_model_predict_v2(
        &model_v2, features_v2, &decision) == DSP_ERR_INVALID_ARG);
    model_v2.feature_count = DSP_BASS_MODEL_FEATURE_COUNT_V2;
    model_v2.feature_schema_version = DSP_BASS_FEATURE_SCHEMA_VERSION;
    assert(dsp_bass_character_model_predict_v2(
        &model_v2, features_v2, &decision) == DSP_ERR_INVALID_ARG);
    model_v2.feature_schema_version = DSP_BASS_FEATURE_SCHEMA_VERSION_V2;
    features_v2[22] = std::numeric_limits<float>::quiet_NaN();
    assert(dsp_bass_character_model_predict_v2(
        &model_v2, features_v2, &decision) == DSP_ERR_INVALID_ARG);

    DspTrackScanSession* incomplete = dsp_track_scan_create();
    assert(incomplete != nullptr);
    assert(dsp_track_scan_begin(incomplete, 8.0) == DSP_OK);
    float invalid_features[DSP_BASS_MODEL_FEATURE_COUNT]{};
    uint32_t invalid_class = 0;
    float invalid_confidence = 0.0f;
    assert(dsp_track_scan_extract_content_features(incomplete, invalid_features,
        &invalid_class, &invalid_confidence) == DSP_ERR_INVALID_ARG);
    dsp_track_scan_destroy(incomplete);

    // The host can obtain the exact schema-v1 vector and heuristic fallback
    // from a completed scan, rather than reimplementing feature extraction.
    DspTrackScanSession* scan = dsp_track_scan_create();
    assert(scan != nullptr);
    assert(dsp_track_scan_begin(scan, 8.0) == DSP_OK);
    constexpr int sample_rate = 48000;
    constexpr int total_frames = sample_rate * 8;
    std::vector<float> pcm(4096 * 2);
    int offset = 0;
    while (offset < total_frames) {
        const int frames = std::min<int>(4096, total_frames - offset);
        for (int i = 0; i < frames; ++i) {
            const float sample = 0.12f * std::sin(
                2.0 * 3.14159265358979323846 * 110.0 *
                static_cast<double>(offset + i) / sample_rate);
            pcm[2 * i] = sample;
            pcm[2 * i + 1] = sample;
        }
        assert(dsp_track_scan_add_audio_block(
            scan, pcm.data(), static_cast<std::size_t>(frames), 2, sample_rate) == DSP_OK);
        offset += frames;
    }
    assert(dsp_track_scan_finalize(scan) == DSP_OK);
    float extracted[DSP_BASS_MODEL_FEATURE_COUNT]{};
    uint32_t heuristic_class = 99;
    float heuristic_confidence = -1.0f;
    assert(dsp_track_scan_extract_content_features(
        scan, extracted, &heuristic_class, &heuristic_confidence) == DSP_OK);
    for (float value : extracted) assert(std::isfinite(value) && value >= 0.0f && value <= 1.0f);
    assert(heuristic_class <= DSP_BASS_CHARACTER_BROAD_OR_BALANCED);
    assert(std::isfinite(heuristic_confidence) &&
           heuristic_confidence >= 0.0f && heuristic_confidence <= 1.0f);

    DspTrackScanSnapshotV2 snapshot_v2{};
    assert(dsp_track_scan_get_snapshot_v2(scan, &snapshot_v2) == DSP_OK);
    assert(snapshot_v2.base.state == DSP_TRACK_SCAN_COMPLETED);
    for (float value : snapshot_v2.bounded_bass_band_rms_db)
        assert(std::isfinite(value));
    for (float value : snapshot_v2.bounded_bass_band_prominence_db)
        assert(std::isfinite(value) && value >= -144.0f && value <= 144.0f);
    float extracted_v2[DSP_BASS_MODEL_FEATURE_COUNT_V2]{};
    uint32_t heuristic_v2 = 99;
    float confidence_v2 = -1.0f;
    assert(dsp_track_scan_extract_content_features_v2(
        scan, extracted_v2, &heuristic_v2, &confidence_v2) == DSP_OK);
    for (std::size_t i = 0; i < DSP_BASS_MODEL_FEATURE_COUNT; ++i)
        assert(std::fabs(extracted_v2[i] - extracted[i]) < 1.0e-6f);
    for (std::size_t i = DSP_BASS_MODEL_FEATURE_COUNT;
         i < DSP_BASS_MODEL_FEATURE_COUNT_V2; ++i)
        assert(std::isfinite(extracted_v2[i]) &&
               extracted_v2[i] >= 0.0f && extracted_v2[i] <= 1.0f);
    assert(heuristic_v2 == heuristic_class);
    assert(std::fabs(confidence_v2 - heuristic_confidence) < 1.0e-6f);
    dsp_track_scan_destroy(scan);

    return 0;
}
