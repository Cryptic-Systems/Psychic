#include "dsp_engine.h"

#include <cmath>
#include <cstdio>
#include <vector>

static int fail(int n) {
    std::fprintf(stderr, "adaptive_eq_processing_tests failure at check %d\n", n);
    return n;
}

static DspEngine* make_engine() {
    DspConfig cfg{};
    cfg.sample_rate = 48000.f;
    cfg.channels = 2;
    cfg.max_block = 512;
    cfg.enable_eq = 1;
    cfg.enable_limiter = 0;
    DspEngine* engine = dsp_create(&cfg);
    if (!engine) return nullptr;

    DspEqBand user_band{};
    user_band.freq_hz = 1000.f;
    user_band.gain_db = -6.f;
    user_band.q = 1.6f;
    user_band.type = 0;
    if (dsp_eq_set_band(engine, 17, &user_band) != DSP_OK) {
        dsp_destroy(engine);
        return nullptr;
    }
    return engine;
}

static double render_rms(DspEngine* engine) {
    constexpr int frames = 8192;
    constexpr int block = 512;
    double energy = 0.0;
    int samples = 0;
    float input[block * 2]{};
    float output[block * 2]{};
    int frame_offset = 0;
    while (frame_offset < frames) {
        for (int i = 0; i < block; ++i) {
            const double phase = 2.0 * 3.14159265358979323846 *
                1000.0 * static_cast<double>(frame_offset + i) / 48000.0;
            const float x = static_cast<float>(0.1 * std::sin(phase));
            input[i * 2] = x;
            input[i * 2 + 1] = x;
        }
        if (dsp_process(engine, input, output, block) != DSP_OK) return -1.0;
        // Ignore the first block while the biquad states settle.
        if (frame_offset >= block) {
            for (int i = 0; i < block * 2; ++i) {
                energy += static_cast<double>(output[i]) * output[i];
                ++samples;
            }
        }
        frame_offset += block;
    }
    return samples > 0 ? std::sqrt(energy / samples) : -1.0;
}

int main() {
    DspEngine* user_only = make_engine();
    if (!user_only) return fail(1);
    const double user_rms = render_rms(user_only);
    dsp_destroy(user_only);
    if (!(user_rms > 0.03 && user_rms < 0.045)) return fail(2);

    DspEngine* layered = make_engine();
    if (!layered) return fail(3);
    float gains[DSP_EQ_MAX_BANDS]{};
    gains[17] = 6.f;
    if (dsp_adaptive_eq_set_gains(layered, gains, DSP_EQ_MAX_BANDS) != DSP_OK)
        return fail(4);
    if (dsp_adaptive_eq_enable(layered, 1) != DSP_OK ||
        !dsp_adaptive_eq_is_enabled(layered)) return fail(5);

    const double layered_rms = render_rms(layered);
    if (!(layered_rms > user_rms * 1.65 &&
          layered_rms < user_rms * 2.15)) {
        dsp_destroy(layered);
        return fail(6);
    }

    // A complete planner result can be applied in one validated control call.
    DspAdaptiveEqPlan automatic_plan{};
    automatic_plan.band_count = DSP_EQ_MAX_BANDS;
    automatic_plan.valid = 1;
    automatic_plan.gain_db[17] = 6.f;
    if (dsp_adaptive_eq_enable(layered, 0) != DSP_OK ||
        dsp_adaptive_eq_apply_plan(layered, &automatic_plan) != DSP_OK ||
        !dsp_adaptive_eq_is_enabled(layered)) {
        dsp_destroy(layered);
        return fail(17);
    }
    const double automatic_rms = render_rms(layered);
    if (!(automatic_rms > user_rms * 1.65 &&
          automatic_rms < user_rms * 2.15)) {
        dsp_destroy(layered);
        return fail(18);
    }
    automatic_plan.valid = 0;
    if (dsp_adaptive_eq_apply_plan(layered, &automatic_plan) !=
        DSP_ERR_INVALID_ARG || !dsp_adaptive_eq_is_enabled(layered)) {
        dsp_destroy(layered);
        return fail(19);
    }

    // Disabling the adaptive layer restores the user's original EQ response.
    if (dsp_adaptive_eq_enable(layered, 0) != DSP_OK ||
        dsp_adaptive_eq_is_enabled(layered)) {
        dsp_destroy(layered);
        return fail(7);
    }
    const double disabled_rms = render_rms(layered);
    dsp_destroy(layered);
    if (std::fabs(disabled_rms - user_rms) > 0.004) return fail(8);

    DspEngine* invalid = make_engine();
    if (!invalid) return fail(9);
    if (dsp_adaptive_eq_set_gains(invalid, gains, DSP_EQ_MAX_BANDS - 1) !=
        DSP_ERR_INVALID_ARG) {
        dsp_destroy(invalid);
        return fail(10);
    }
    gains[3] = 13.f;
    if (dsp_adaptive_eq_set_gains(invalid, gains, DSP_EQ_MAX_BANDS) !=
        DSP_ERR_INVALID_ARG) {
        dsp_destroy(invalid);
        return fail(11);
    }
    dsp_destroy(invalid);

    // The live engine publishes an adaptive-EQ share from the same finite
    // allocation used by bass, preamp and auto-gain.
    DspEngine* budgeted = make_engine();
    if (!budgeted) return fail(12);
    if (dsp_headroom_budget_set_extended(
            budgeted, 0.425f, 0.17f, 0.255f, 0.15f) != DSP_OK)
        return fail(13);
    if (dsp_auto_bass_set_target_db(budgeted, 8.f) != DSP_OK ||
        dsp_auto_bass_enable(budgeted, 1) != DSP_OK ||
        dsp_auto_preamp_set_target_db(budgeted, 8.f) != DSP_OK ||
        dsp_auto_preamp_enable(budgeted, 1) != DSP_OK ||
        dsp_auto_gain_set_max_boost_db(budgeted, 6.f) != DSP_OK ||
        dsp_auto_gain_enable(budgeted, 1) != DSP_OK) {
        dsp_destroy(budgeted);
        return fail(14);
    }
    float budget_input[1024]{}, budget_output[1024]{};
    for (int i = 0; i < 512; ++i) {
        const float x = 0.1f * static_cast<float>(std::sin(
            2.0 * 3.14159265358979323846 * 440.0 * i / 48000.0));
        budget_input[i * 2] = x;
        budget_input[i * 2 + 1] = x;
    }
    if (dsp_process(budgeted, budget_input, budget_output, 512) != DSP_OK) {
        dsp_destroy(budgeted);
        return fail(15);
    }
    const float eq_budget = dsp_adaptive_eq_get_headroom_budget_db(budgeted);
    dsp_destroy(budgeted);
    if (!(eq_budget > 0.f && eq_budget <= 12.f)) return fail(16);

    return 0;
}
