#include "dsp_engine.h"
#include <cassert>

int main() {
    DspOutputRouteEvidence evidence{};
    DspOutputRouteProfile profile{};
    evidence.host_form_factor = DSP_HOST_FORM_FACTOR_PHONE;
    evidence.transport = DSP_ROUTE_TRANSPORT_BUILT_IN;
    evidence.usage = DSP_ROUTE_USAGE_MEDIA;
    evidence.output_is_sink = 1;
    evidence.has_media_capability = 1;
    evidence.route_identity = 0x12345678u;
    assert(dsp_classify_output_route(&evidence, &profile) == DSP_OK);
    assert(profile.kind == DSP_OUTPUT_DEVICE_PHONE_SPEAKER);
    assert(profile.classification_confidence >= 0.95f);
    assert(profile.route_identity == evidence.route_identity);

    // Bluetooth by itself must never classify as car audio.
    evidence.transport = DSP_ROUTE_TRANSPORT_BLUETOOTH;
    assert(dsp_classify_output_route(&evidence, &profile) == DSP_OK);
    assert(profile.kind == DSP_OUTPUT_DEVICE_BLUETOOTH_HEADPHONES);

    evidence.usage = DSP_ROUTE_USAGE_EXPLICIT_CAR_AUDIO;
    assert(dsp_classify_output_route(&evidence, &profile) == DSP_OK);
    assert(profile.kind == DSP_OUTPUT_DEVICE_CAR_AUDIO);

    evidence.usage = DSP_ROUTE_USAGE_COMMUNICATIONS;
    assert(dsp_classify_output_route(&evidence, &profile) == DSP_OK);
    assert(profile.kind == DSP_OUTPUT_DEVICE_UNKNOWN);
    evidence.usage = DSP_ROUTE_USAGE_MEDIA;
    evidence.output_is_sink = 0;
    assert(dsp_classify_output_route(&evidence, &profile) == DSP_OK);
    assert(profile.kind == DSP_OUTPUT_DEVICE_UNKNOWN);

    evidence.output_is_sink = 1;
    evidence.host_form_factor = 99;
    assert(dsp_classify_output_route(&evidence, &profile) == DSP_ERR_INVALID_ARG);
    assert(dsp_classify_output_route(nullptr, &profile) == DSP_ERR_INVALID_ARG);
    assert(dsp_classify_output_route(&evidence, nullptr) == DSP_ERR_INVALID_ARG);
    return 0;
}
