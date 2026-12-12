#include "dsp_engine.h"

#include <cassert>
#include <cmath>
#include <limits>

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
    return 0;
}
