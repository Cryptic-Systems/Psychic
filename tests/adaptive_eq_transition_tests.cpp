#include "dsp_engine.h"

#include <cmath>
#include <cstdio>
#include <vector>

static int fail(int n) {
    std::fprintf(stderr, "adaptive_eq_transition_tests failure at check %d\\n", n);
    return n;
}

int main() {
    DspConfig cfg{};
    cfg.sample_rate = 48000.f;
    cfg.channels = 2;
    cfg.max_block = 512;
    cfg.enable_limiter = 0;
    DspEngine* engine = dsp_create(&cfg);
    if (!engine) return fail(1);

    if (std::fabs(dsp_adaptive_eq_get_transition_ms(engine) - 25.f) > 1e-4f)
        return fail(2);
    if (dsp_adaptive_eq_set_transition_ms(engine, -1.f) != DSP_ERR_INVALID_ARG)
        return fail(3);
    if (dsp_adaptive_eq_set_transition_ms(engine, 501.f) != DSP_ERR_INVALID_ARG)
        return fail(16);
    if (dsp_adaptive_eq_set_transition_ms(engine, NAN) != DSP_ERR_INVALID_ARG)
        return fail(17);
    if (dsp_adaptive_eq_set_transition_ms(engine, 20.f) != DSP_OK)
        return fail(4);

    float gains[DSP_EQ_MAX_BANDS]{};
    gains[17] = 6.f;
    if (dsp_adaptive_eq_set_gains(engine, gains, DSP_EQ_MAX_BANDS) != DSP_OK ||
        dsp_adaptive_eq_enable(engine, 1) != DSP_OK) return fail(5);

    constexpr int block = 256;
    std::vector<float> input(block * 2), output(block * 2);
    float previous = 0.f;
    float maximum_step = 0.f;
    int frame = 0;
    for (int pass = 0; pass < 12; ++pass) {
        for (int i = 0; i < block; ++i) {
            const double phase = 2.0 * 3.14159265358979323846 *
                1000.0 * static_cast<double>(frame + i) / 48000.0;
            input[i * 2] = input[i * 2 + 1] =
                static_cast<float>(0.1 * std::sin(phase));
        }
        if (dsp_process(engine, input.data(), output.data(), block) != DSP_OK)
            return fail(6);
        for (float sample : output) {
            if (!std::isfinite(sample)) return fail(7);
            maximum_step = std::max(maximum_step, std::fabs(sample - previous));
            previous = sample;
        }
        frame += block;
    }
    // Both channels must follow the same transition envelope and remain
    // sample-identical for identical input.
    if (std::fabs(output[0] - output[1]) > 1e-7f) return fail(15);

    // The crossfade must converge to the requested 6 dB boost.
    double energy = 0.0;
    for (int pass = 0; pass < 12; ++pass) {
        for (int i = 0; i < block; ++i) {
            const double phase = 2.0 * 3.14159265358979323846 *
                1000.0 * static_cast<double>(frame + i) / 48000.0;
            input[i * 2] = input[i * 2 + 1] =
                static_cast<float>(0.1 * std::sin(phase));
        }
        if (dsp_process(engine, input.data(), output.data(), block) != DSP_OK)
            return fail(8);
        for (float sample : output) energy += sample * sample;
        frame += block;
    }
    const double rms = std::sqrt(energy / (12.0 * block * 2.0));
    std::fprintf(stderr, "adaptive EQ settled RMS: %.9f\n", rms);
    if (!(rms > 0.10 && rms < 0.18)) return fail(9);
    if (!(maximum_step < 0.08f)) return fail(10);

    // Disable must fade the wet layer out sample-continuously. The processor
    // must continue advancing the runtime even after enabled becomes false.
    if (dsp_adaptive_eq_enable(engine, 0) != DSP_OK) return fail(11);
    float disable_previous = output.back();
    float disable_maximum_step = 0.f;
    for (int pass = 0; pass < 12; ++pass) {
        for (int i = 0; i < block; ++i) {
            const double phase = 2.0 * 3.14159265358979323846 *
                1000.0 * static_cast<double>(frame + i) / 48000.0;
            input[i * 2] = input[i * 2 + 1] =
                static_cast<float>(0.1 * std::sin(phase));
        }
        if (dsp_process(engine, input.data(), output.data(), block) != DSP_OK)
            return fail(12);
        for (float sample : output) {
            disable_maximum_step = std::max(
                disable_maximum_step, std::fabs(sample - disable_previous));
            disable_previous = sample;
        }
        frame += block;
    }
    if (dsp_adaptive_eq_is_enabled(engine)) return fail(13);
    if (!(disable_maximum_step < 0.08f)) return fail(18);

    // Zero milliseconds is an explicit immediate-transition override.
    if (dsp_adaptive_eq_set_transition_ms(engine, 0.f) != DSP_OK ||
        std::fabs(dsp_adaptive_eq_get_transition_ms(engine)) > 1e-6f)
        return fail(14);
    dsp_destroy(engine);
    return 0;
}
