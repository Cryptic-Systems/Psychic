#pragma once
/*
 * Conservative host/control-thread policy for harmonic virtual bass.
 * It only recommends a bounded intensity. Hosts remain responsible for
 * routing the result through the existing auto-VB control API and shared
 * headroom allocator; this policy never runs in the audio callback.
 */
#include "bass_character_intelligence.h"
#include "output_device_intelligence.h"
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace dsp {

enum class HarmonicVirtualBassReason : uint32_t {
    Disabled = 0,
    UnknownDevice,
    UnsupportedDevice,
    InsufficientTrackData,
    LowConfidence,
    UnsuitableBassCharacter,
    InsufficientHeadroom,
    Active
};

struct HarmonicVirtualBassDecision {
    bool enabled = false;
    float amount = 0.f;
    float confidence = 0.f;
    HarmonicVirtualBassReason reason = HarmonicVirtualBassReason::Disabled;
};

class HarmonicVirtualBassPolicy {
public:
    static HarmonicVirtualBassDecision plan(
        const BassCharacterReport& bass,
        const OutputDeviceProfile& device,
        bool automation_enabled,
        float requested_amount,
        float available_headroom_db) noexcept {
        HarmonicVirtualBassDecision out{};
        if (!automation_enabled) {
            out.reason = HarmonicVirtualBassReason::Disabled;
            return out;
        }
        if (device.kind == OutputDeviceKind::Unknown ||
            !std::isfinite(device.classification_confidence) ||
            device.classification_confidence < 0.80f ||
            device.classification_confidence > 1.f) {
            out.reason = HarmonicVirtualBassReason::UnknownDevice;
            return out;
        }

        float device_cap = 0.f;
        switch (device.kind) {
        case OutputDeviceKind::PhoneSpeaker: device_cap = 0.45f; break;
        case OutputDeviceKind::TabletSpeaker: device_cap = 0.38f; break;
        case OutputDeviceKind::LaptopSpeaker: device_cap = 0.32f; break;
        default:
            out.reason = HarmonicVirtualBassReason::UnsupportedDevice;
            return out;
        }

        if (!bass.sufficient_data) {
            out.reason = HarmonicVirtualBassReason::InsufficientTrackData;
            return out;
        }
        if (!std::isfinite(bass.confidence) || bass.confidence < 0.75f ||
            bass.confidence > 1.f) {
            out.reason = HarmonicVirtualBassReason::LowConfidence;
            return out;
        }
        if (bass.character != BassCharacter::DeepSubDominant) {
            out.reason = HarmonicVirtualBassReason::UnsuitableBassCharacter;
            return out;
        }
        if (!std::isfinite(available_headroom_db) ||
            available_headroom_db < 1.0f) {
            out.reason = HarmonicVirtualBassReason::InsufficientHeadroom;
            return out;
        }
        if (!std::isfinite(requested_amount) || requested_amount <= 0.f) {
            out.reason = HarmonicVirtualBassReason::Disabled;
            return out;
        }

        const float requested = std::max(0.f, std::min(1.f, requested_amount));
        const float confidence_scale = std::max(0.f, std::min(
            1.f, (bass.confidence - 0.65f) / 0.30f));
        out.amount = std::min(device_cap, requested) * confidence_scale;
        out.amount = std::max(0.f, std::min(device_cap, out.amount));
        out.confidence = std::min(bass.confidence,
                                  device.classification_confidence);
        out.enabled = out.amount > 0.01f;
        out.reason = out.enabled ? HarmonicVirtualBassReason::Active
                                 : HarmonicVirtualBassReason::LowConfidence;
        return out;
    }
};

} // namespace dsp
