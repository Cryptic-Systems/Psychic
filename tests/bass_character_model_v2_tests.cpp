#include "core/bass_character_model_v2.h"

#include <cassert>
#include <cmath>
#include <limits>

int main() {
    dsp::BassCharacterModelV2 model{};
    model.model_schema_version = dsp::kBassModelSchemaVersion;
    model.feature_schema_version = dsp::kBassFeatureSchemaVersionV2;
    model.feature_count = dsp::kBassModelFeatureCountV2;
    model.class_count = 2;
    model.class_ids[0] = static_cast<uint32_t>(dsp::BassModelCharacter::DeepSubDominant);
    model.class_ids[1] = static_cast<uint32_t>(dsp::BassModelCharacter::TransientWeighted);
    model.biases[0] = 2.0f;
    model.temperature = 1.0f;
    model.global_minimum_probability = 0.5f;
    model.class_minimum_probability[0] = 0.6f;
    model.class_minimum_probability[1] = 0.6f;

    std::array<float, dsp::kBassModelFeatureCountV2> features{};
    features[19] = 0.8f;
    features[20] = 0.6f;
    features[21] = 0.4f;
    features[22] = 0.2f;
    dsp::BassCharacterModelDecision decision{};
    assert(dsp::BassCharacterModelRuntimeV2::predict(model, features, decision));
    assert(decision.valid && decision.accepted);
    assert(decision.character == dsp::BassModelCharacter::DeepSubDominant);
    assert(std::isfinite(decision.confidence));

    model.class_minimum_probability[0] = 0.99999f;
    assert(dsp::BassCharacterModelRuntimeV2::predict(model, features, decision));
    assert(decision.valid && !decision.accepted);

    model.feature_schema_version = 1;
    assert(!dsp::BassCharacterModelRuntimeV2::predict(model, features, decision));
    model.feature_schema_version = dsp::kBassFeatureSchemaVersionV2;
    model.feature_count = 19;
    assert(!dsp::BassCharacterModelRuntimeV2::predict(model, features, decision));
    model.feature_count = dsp::kBassModelFeatureCountV2;
    model.class_ids[1] = model.class_ids[0];
    assert(!dsp::BassCharacterModelRuntimeV2::predict(model, features, decision));
    model.class_ids[1] = static_cast<uint32_t>(dsp::BassModelCharacter::TransientWeighted);
    features[22] = std::numeric_limits<float>::quiet_NaN();
    assert(!dsp::BassCharacterModelRuntimeV2::predict(model, features, decision));
    return 0;
}
