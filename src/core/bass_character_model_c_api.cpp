#include "dsp_engine.h"
#include "core/bass_character_model.h"
#include "core/bass_character_model_v2.h"
#include "core/track_content_features.h"
#include "core/bass_character_intelligence.h"

#include <array>


extern "C" DspError dsp_track_scan_extract_content_features(
    const DspTrackScanSession* session,
    float features[DSP_BASS_MODEL_FEATURE_COUNT],
    uint32_t* heuristic_character,
    float* heuristic_confidence) {
    if (!session || !features || !heuristic_character || !heuristic_confidence)
        return DSP_ERR_INVALID_ARG;
    DspTrackScanSnapshot snapshot{};
    const DspError result = dsp_track_scan_get_snapshot(session, &snapshot);
    if (result != DSP_OK) return result;
    if (snapshot.state != DSP_TRACK_SCAN_COMPLETED || !snapshot.report_ready)
        return DSP_ERR_INVALID_ARG;

    dsp::TrackAnalysisSummary analysis{};
    const auto& source = snapshot.analysis;
    analysis.duration_seconds = source.duration_seconds;
    analysis.active_seconds = source.active_seconds;
    analysis.silence_seconds = source.silence_seconds;
    analysis.integrated_rms_db = source.integrated_rms_db;
    analysis.bass_rms_db = source.bass_rms_db;
    analysis.bass_prominence_db = source.bass_prominence_db;
    for (std::size_t i = 0; i < 8; ++i) {
        analysis.band_rms_db[i] = source.band_rms_db[i];
        analysis.band_prominence_db[i] = source.band_prominence_db[i];
    }
    analysis.spectral_confidence = source.spectral_confidence;
    analysis.sample_peak_db = source.sample_peak_db;
    analysis.sample_peak_safety_ceiling_db = source.sample_peak_safety_ceiling_db;
    analysis.required_sample_peak_reduction_db = source.required_sample_peak_reduction_db;
    analysis.true_peak_db = source.true_peak_db;
    analysis.true_peak_safety_ceiling_db = source.true_peak_safety_ceiling_db;
    analysis.required_true_peak_reduction_db = source.required_true_peak_reduction_db;
    analysis.true_peak_confidence = source.true_peak_confidence;
    analysis.required_output_reduction_db = source.required_output_reduction_db;
    analysis.mean_crest_db = source.mean_crest_db;
    analysis.max_crest_db = source.max_crest_db;
    analysis.crest_p90_db = source.crest_p90_db;
    analysis.high_crest_seconds_ratio = source.high_crest_seconds_ratio;
    analysis.loudness_p10_db = source.loudness_p10_db;
    analysis.loudness_p50_db = source.loudness_p50_db;
    analysis.loudness_p95_db = source.loudness_p95_db;
    analysis.loudness_range_db = source.loudness_range_db;
    analysis.rising_seconds = source.rising_seconds;
    analysis.falling_seconds = source.falling_seconds;
    analysis.transition_seconds = source.transition_seconds;

    const auto vector = dsp::TrackContentFeatureExtractor::extract(analysis);
    if (!vector.valid) return DSP_ERR_INVALID_ARG;
    const auto heuristic = dsp::BassCharacterIntelligence::classify(analysis);
    for (std::size_t i = 0; i < vector.values.size(); ++i)
        features[i] = vector.values[i];
    *heuristic_character = static_cast<uint32_t>(heuristic.character);
    *heuristic_confidence = heuristic.confidence;
    return DSP_OK;
}
extern "C" DspError dsp_track_scan_extract_content_features_v2(
    const DspTrackScanSession* session,
    float features[DSP_BASS_MODEL_FEATURE_COUNT_V2],
    uint32_t* heuristic_character,
    float* heuristic_confidence) {
    if (!session || !features || !heuristic_character || !heuristic_confidence)
        return DSP_ERR_INVALID_ARG;
    DspTrackScanSnapshotV2 snapshot{};
    const DspError result = dsp_track_scan_get_snapshot_v2(session, &snapshot);
    if (result != DSP_OK) return result;
    if (snapshot.base.state != DSP_TRACK_SCAN_COMPLETED || !snapshot.base.report_ready)
        return DSP_ERR_INVALID_ARG;

    dsp::TrackAnalysisSummary analysis{};
    const auto& source = snapshot.base.analysis;
    analysis.duration_seconds = source.duration_seconds;
    analysis.active_seconds = source.active_seconds;
    analysis.silence_seconds = source.silence_seconds;
    analysis.integrated_rms_db = source.integrated_rms_db;
    analysis.bass_rms_db = source.bass_rms_db;
    analysis.bass_prominence_db = source.bass_prominence_db;
    for (std::size_t i = 0; i < 8; ++i) {
        analysis.band_rms_db[i] = source.band_rms_db[i];
        analysis.band_prominence_db[i] = source.band_prominence_db[i];
    }
    analysis.spectral_confidence = source.spectral_confidence;
    analysis.sample_peak_db = source.sample_peak_db;
    analysis.sample_peak_safety_ceiling_db = source.sample_peak_safety_ceiling_db;
    analysis.required_sample_peak_reduction_db = source.required_sample_peak_reduction_db;
    analysis.true_peak_db = source.true_peak_db;
    analysis.true_peak_safety_ceiling_db = source.true_peak_safety_ceiling_db;
    analysis.required_true_peak_reduction_db = source.required_true_peak_reduction_db;
    analysis.true_peak_confidence = source.true_peak_confidence;
    analysis.required_output_reduction_db = source.required_output_reduction_db;
    analysis.mean_crest_db = source.mean_crest_db;
    analysis.max_crest_db = source.max_crest_db;
    analysis.crest_p90_db = source.crest_p90_db;
    analysis.high_crest_seconds_ratio = source.high_crest_seconds_ratio;
    analysis.loudness_p10_db = source.loudness_p10_db;
    analysis.loudness_p50_db = source.loudness_p50_db;
    analysis.loudness_p95_db = source.loudness_p95_db;
    analysis.loudness_range_db = source.loudness_range_db;
    analysis.rising_seconds = source.rising_seconds;
    analysis.falling_seconds = source.falling_seconds;
    analysis.transition_seconds = source.transition_seconds;

    for (std::size_t i = 0; i < 4; ++i) {
        analysis.bounded_bass_band_rms_db[i] = snapshot.bounded_bass_band_rms_db[i];
        analysis.bounded_bass_band_prominence_db[i] =
            snapshot.bounded_bass_band_prominence_db[i];
    }
    const auto vector = dsp::TrackContentFeatureExtractorV2::extract(analysis);
    if (!vector.valid) return DSP_ERR_INVALID_ARG;
    const auto heuristic = dsp::BassCharacterIntelligence::classify(analysis);
    for (std::size_t i = 0; i < vector.values.size(); ++i)
        features[i] = vector.values[i];
    *heuristic_character = static_cast<uint32_t>(heuristic.character);
    *heuristic_confidence = heuristic.confidence;
    return DSP_OK;
}

extern "C" DspError dsp_bass_character_model_predict(
    const DspBassCharacterModel* input,
    const float features[DSP_BASS_MODEL_FEATURE_COUNT],
    DspBassCharacterModelDecision* out) {
    if (!input || !features || !out) return DSP_ERR_INVALID_ARG;

    dsp::BassCharacterModel model{};
    model.model_schema_version = input->model_schema_version;
    model.feature_schema_version = input->feature_schema_version;
    model.feature_count = input->feature_count;
    model.class_count = input->class_count;
    model.temperature = input->temperature;
    model.global_minimum_probability = input->global_minimum_probability;
    for (std::size_t c = 0; c < DSP_BASS_MODEL_MAX_CLASSES; ++c) {
        model.class_ids[c] = input->class_ids[c];
        model.biases[c] = input->biases[c];
        model.class_minimum_probability[c] = input->class_minimum_probability[c];
        for (std::size_t k = 0; k < DSP_BASS_MODEL_FEATURE_COUNT; ++k)
            model.weights[c][k] = input->weights[c][k];
    }
    std::array<float, DSP_BASS_MODEL_FEATURE_COUNT> vector{};
    for (std::size_t k = 0; k < vector.size(); ++k) vector[k] = features[k];

    dsp::BassCharacterModelDecision decision{};
    if (!dsp::BassCharacterModelRuntime::predict(model, vector, decision))
        return DSP_ERR_INVALID_ARG;

    DspBassCharacterModelDecision result{};
    result.valid = decision.valid ? 1 : 0;
    result.accepted = decision.accepted ? 1 : 0;
    result.character = static_cast<uint32_t>(decision.character);
    result.confidence = decision.confidence;
    *out = result;
    return DSP_OK;
}

extern "C" DspError dsp_bass_character_model_predict_v2(
    const DspBassCharacterModelV2* input,
    const float features[DSP_BASS_MODEL_FEATURE_COUNT_V2],
    DspBassCharacterModelDecision* out) {
    if (!input || !features || !out) return DSP_ERR_INVALID_ARG;

    dsp::BassCharacterModelV2 model{};
    model.model_schema_version = input->model_schema_version;
    model.feature_schema_version = input->feature_schema_version;
    model.feature_count = input->feature_count;
    model.class_count = input->class_count;
    model.temperature = input->temperature;
    model.global_minimum_probability = input->global_minimum_probability;
    for (std::size_t c = 0; c < DSP_BASS_MODEL_MAX_CLASSES; ++c) {
        model.class_ids[c] = input->class_ids[c];
        model.biases[c] = input->biases[c];
        model.class_minimum_probability[c] = input->class_minimum_probability[c];
        for (std::size_t k = 0; k < DSP_BASS_MODEL_FEATURE_COUNT_V2; ++k)
            model.weights[c][k] = input->weights[c][k];
    }
    std::array<float, DSP_BASS_MODEL_FEATURE_COUNT_V2> vector{};
    for (std::size_t k = 0; k < vector.size(); ++k) vector[k] = features[k];

    dsp::BassCharacterModelDecision decision{};
    if (!dsp::BassCharacterModelRuntimeV2::predict(model, vector, decision))
        return DSP_ERR_INVALID_ARG;

    DspBassCharacterModelDecision result{};
    result.valid = decision.valid ? 1 : 0;
    result.accepted = decision.accepted ? 1 : 0;
    result.character = static_cast<uint32_t>(decision.character);
    result.confidence = decision.confidence;
    *out = result;
    return DSP_OK;
}
