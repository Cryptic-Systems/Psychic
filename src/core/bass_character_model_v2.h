#pragma once
/* Additive schema-v2 host-side model runtime. Schema-v1 ABI remains untouched. */
#include "bass_character_model.h"

namespace dsp {

constexpr uint32_t kBassFeatureSchemaVersionV2 = 2;
constexpr std::size_t kBassModelFeatureCountV2 = 23;

struct BassCharacterModelV2 {
    uint32_t model_schema_version = 0;
    uint32_t feature_schema_version = 0;
    uint32_t feature_count = 0;
    uint32_t class_count = 0;
    std::array<uint32_t, kBassModelMaxClasses> class_ids{};
    std::array<std::array<float, kBassModelFeatureCountV2>, kBassModelMaxClasses> weights{};
    std::array<float, kBassModelMaxClasses> biases{};
    float temperature = 1.0f;
    float global_minimum_probability = 0.0f;
    std::array<float, kBassModelMaxClasses> class_minimum_probability{};
};

class BassCharacterModelRuntimeV2 {
public:
    static bool predict(const BassCharacterModelV2& model,
                        const std::array<float, kBassModelFeatureCountV2>& features,
                        BassCharacterModelDecision& out) noexcept {
        if (!valid_model(model)) return false;
        for (float value : features)
            if (!std::isfinite(value) || value < 0.0f || value > 1.0f) return false;

        std::array<double, kBassModelMaxClasses> logits{};
        double peak = -std::numeric_limits<double>::infinity();
        for (uint32_t c = 0; c < model.class_count; ++c) {
            double value = model.biases[c];
            for (std::size_t k = 0; k < kBassModelFeatureCountV2; ++k)
                value += static_cast<double>(features[k]) * model.weights[c][k];
            logits[c] = value / model.temperature;
            peak = std::max(peak, logits[c]);
        }
        std::array<double, kBassModelMaxClasses> probabilities{};
        double total = 0.0;
        for (uint32_t c = 0; c < model.class_count; ++c) {
            probabilities[c] = std::exp(std::max(-80.0, logits[c] - peak));
            total += probabilities[c];
        }
        if (!std::isfinite(total) || total <= 0.0) return false;

        uint32_t best = 0;
        for (uint32_t c = 0; c < model.class_count; ++c) {
            probabilities[c] /= total;
            if (probabilities[c] > probabilities[best]) best = c;
        }
        BassCharacterModelDecision result{};
        result.valid = true;
        result.character = static_cast<BassModelCharacter>(model.class_ids[best]);
        result.confidence = static_cast<float>(probabilities[best]);
        result.accepted = result.confidence >= std::max(
            model.global_minimum_probability, model.class_minimum_probability[best]);
        out = result;
        return true;
    }

private:
    static bool valid_model(const BassCharacterModelV2& model) noexcept {
        if (model.model_schema_version != kBassModelSchemaVersion ||
            model.feature_schema_version != kBassFeatureSchemaVersionV2 ||
            model.feature_count != kBassModelFeatureCountV2 ||
            model.class_count < 2 || model.class_count > kBassModelMaxClasses ||
            !std::isfinite(model.temperature) || model.temperature < 0.5f ||
            model.temperature > 3.0f ||
            !std::isfinite(model.global_minimum_probability) ||
            model.global_minimum_probability < 0.0f ||
            model.global_minimum_probability > 1.00001f) return false;
        std::array<bool, kBassModelMaxClasses> seen{};
        for (uint32_t c = 0; c < model.class_count; ++c) {
            if (model.class_ids[c] >= kBassModelMaxClasses || seen[model.class_ids[c]] ||
                !std::isfinite(model.biases[c]) || std::fabs(model.biases[c]) > 64.0f ||
                !std::isfinite(model.class_minimum_probability[c]) ||
                model.class_minimum_probability[c] < 0.0f ||
                model.class_minimum_probability[c] > 1.00001f) return false;
            seen[model.class_ids[c]] = true;
            for (float weight : model.weights[c])
                if (!std::isfinite(weight) || std::fabs(weight) > 64.0f) return false;
        }
        return true;
    }
};

} // namespace dsp
