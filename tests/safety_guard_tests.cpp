#include "dsp_engine.h"

#include <cmath>
#include <cstdio>

static int fail(int n) {
    std::fprintf(stderr, "safety_guard_tests failure at check %d\n", n);
    return n;
}

static DspEngine* create_engine() {
    DspConfig cfg{};
    cfg.sample_rate = 48000.f;
    cfg.channels = 2;
    cfg.max_block = 512;
    cfg.enable_eq = 0;
    cfg.enable_limiter = 0; // Safety must remain active without the creative limiter.
    cfg.enable_dither = 0;
    return dsp_create(&cfg);
}

static void fill_sine(float* buffer, int frames, float amplitude,
                      int start_frame = 0) {
    for (int i = 0; i < frames; ++i) {
        const double phase = 2.0 * 3.14159265358979323846 *
            1000.0 * static_cast<double>(start_frame + i) / 48000.0;
        const float x = amplitude * static_cast<float>(std::sin(phase));
        buffer[i * 2] = x;
        buffer[i * 2 + 1] = x;
    }
}

int main() {
    DspEngine* engine = create_engine();
    if (!engine) return fail(1);
    if (dsp_limiter_is_enabled(engine) != 0) {
        dsp_destroy(engine);
        return fail(2);
    }
    if (dsp_safety_get_reduction_db(engine) != 0.f) {
        dsp_destroy(engine);
        return fail(3);
    }

    float input[1024]{};
    float output[1024]{};
    fill_sine(input, 512, 1.2f);
    if (dsp_process(engine, input, output, 512) != DSP_OK) {
        dsp_destroy(engine);
        return fail(4);
    }

    float output_peak = 0.f;
    for (float value : output) {
        const float magnitude = std::fabs(value);
        if (magnitude > output_peak) output_peak = magnitude;
    }
    if (output_peak > 0.892f) {
        dsp_destroy(engine);
        return fail(5);
    }
    if (dsp_safety_get_reduction_db(engine) < 2.4f) {
        dsp_destroy(engine);
        return fail(6);
    }
    if (dsp_safety_get_true_peak_db(engine) < 1.f) {
        dsp_destroy(engine);
        return fail(7);
    }

    // Release is smoothed: a quiet block reduces, but does not instantly clear,
    // the safety gain reduction retained from the preceding hot block.
    for (int i = 0; i < 1024; ++i) input[i] = 0.f;
    const float before_release = dsp_safety_get_reduction_db(engine);
    if (dsp_process(engine, input, output, 512) != DSP_OK) {
        dsp_destroy(engine);
        return fail(8);
    }
    const float after_release = dsp_safety_get_reduction_db(engine);
    if (!(after_release < before_release && after_release > 0.f)) {
        dsp_destroy(engine);
        return fail(9);
    }

    // The safety stage does not attenuate a clean signal below its ceiling.
    DspEngine* clean = create_engine();
    if (!clean) {
        dsp_destroy(engine);
        return fail(10);
    }
    fill_sine(input, 512, 0.25f);
    if (dsp_process(clean, input, output, 512) != DSP_OK ||
        dsp_safety_get_reduction_db(clean) > 1e-4f) {
        dsp_destroy(clean);
        dsp_destroy(engine);
        return fail(11);
    }
    dsp_destroy(clean);
    dsp_destroy(engine);
    return 0;
}
