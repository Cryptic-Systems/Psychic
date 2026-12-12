#include "dsp_engine.h"
#include "core/bass_character_model.h"

#include <array>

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
