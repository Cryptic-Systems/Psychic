#include "dsp_engine.h"

#include <algorithm>

#include <cmath>
#include <cstdio>
#include <vector>

static int fail(int n) {
    std::fprintf(stderr, "adaptive_eq_transition_tests failure at check %d\\n", n);
    return n;
}



// Sustained crossfade stress: independent deck engines, rapidly changing plans,
// repeated enable/disable transitions, format reconfiguration, and long silence.
static int run_crossfade_stress() {
    DspConfig cfg{};
    cfg.sample_rate = 48000.f;
    cfg.channels = 2;
    cfg.max_block = 512;
    cfg.enable_limiter = 0;
    DspEngine* active = dsp_create(&cfg);
    DspEngine* incoming = dsp_create(&cfg);
    if (!active || !incoming) {
        if (active) dsp_destroy(active);
        if (incoming) dsp_destroy(incoming);
        return 101;
    }

    constexpr int capacity = 512;
    std::vector<float> in_a(capacity * 2), in_b(capacity * 2);
    std::vector<float> out_a(capacity * 2), out_b(capacity * 2);
    const int sizes[] = {1, 3, 7, 16, 31, 63, 127, 191, 255, 383, 511, 512};
    float previous_mix = 0.f;
    float largest_step = 0.f;
    float largest_peak = 0.f;
    int frame = 0;
    int iteration = 0;

    for (int cycle = 0; cycle < 24; ++cycle) {
        for (int nframes : sizes) {
            float plan_a[DSP_EQ_MAX_BANDS]{};
            float plan_b[DSP_EQ_MAX_BANDS]{};
            plan_a[(iteration % 3 == 0) ? 17 : ((iteration % 3 == 1) ? 8 : 22)] =
                (iteration % 4 == 0) ? 3.f : ((iteration % 4 == 1) ? -2.f : 1.5f);
            plan_b[(iteration % 2 == 0) ? 22 : 10] =
                (iteration % 3 == 0) ? 2.5f : -1.5f;
            if (dsp_adaptive_eq_set_gains(active, plan_a, DSP_EQ_MAX_BANDS) != DSP_OK ||
                dsp_adaptive_eq_set_gains(incoming, plan_b, DSP_EQ_MAX_BANDS) != DSP_OK) {
                dsp_destroy(active); dsp_destroy(incoming); return 102;
            }
            // Exercise repeated toggles while a previous transition may still
            // be in flight; each deck owns its own runtime and filter history.
            if (dsp_adaptive_eq_enable(active, (iteration % 11) != 9) != DSP_OK ||
                dsp_adaptive_eq_enable(incoming, (iteration % 7) != 6) != DSP_OK) {
                dsp_destroy(active); dsp_destroy(incoming); return 103;
            }
            for (int i = 0; i < nframes; ++i) {
                const double t = static_cast<double>(frame + i);
                in_a[i * 2] = in_a[i * 2 + 1] =
                    static_cast<float>(0.07 * std::sin(2.0 * 3.141592653589793 *
                                                       55.0 * t / 48000.0));
                in_b[i * 2] = in_b[i * 2 + 1] =
                    static_cast<float>(0.06 * std::sin(2.0 * 3.141592653589793 *
                                                       110.0 * t / 48000.0));
            }
            if (dsp_process(active, in_a.data(), out_a.data(), nframes) != DSP_OK ||
                dsp_process(incoming, in_b.data(), out_b.data(), nframes) != DSP_OK) {
                dsp_destroy(active); dsp_destroy(incoming); return 104;
            }
            for (int i = 0; i < nframes; ++i) {
                const double progress = std::min(1.0,
                    static_cast<double>(frame + i) / 24000.0);
                const double angle = progress * 1.5707963267948966;
                const float mixed = static_cast<float>(
                    std::cos(angle) * out_a[i * 2] +
                    std::sin(angle) * out_b[i * 2]);
                if (!std::isfinite(mixed)) {
                    dsp_destroy(active); dsp_destroy(incoming); return 105;
                }
                largest_peak = std::max(largest_peak, std::fabs(mixed));
                largest_step = std::max(largest_step, std::fabs(mixed - previous_mix));
                previous_mix = mixed;
            }
            frame += nframes;
            ++iteration;
        }
    }
    if (!(largest_peak < 0.25f) || !(largest_step < 0.10f)) {
        std::fprintf(stderr, "stress peak=%g max_step=%g\n", largest_peak, largest_step);
        dsp_destroy(active); dsp_destroy(incoming); return 106;
    }

    // Reconfiguration is a host/control-thread operation at a format boundary.
    // Change both engines, then verify they continue with finite output.
    if (dsp_set_sample_rate(active, 44100.f) != DSP_OK ||
        dsp_set_sample_rate(incoming, 44100.f) != DSP_OK) {
        dsp_destroy(active); dsp_destroy(incoming); return 107;
    }
    for (int nframes : sizes) {
        for (int i = 0; i < nframes; ++i) {
            const double t = static_cast<double>(i);
            in_a[i * 2] = in_a[i * 2 + 1] =
                static_cast<float>(0.04 * std::sin(2.0 * 3.141592653589793 *
                                                   60.0 * t / 44100.0));
            in_b[i * 2] = in_b[i * 2 + 1] =
                static_cast<float>(0.04 * std::sin(2.0 * 3.141592653589793 *
                                                   120.0 * t / 44100.0));
        }
        if (dsp_process(active, in_a.data(), out_a.data(), nframes) != DSP_OK ||
            dsp_process(incoming, in_b.data(), out_b.data(), nframes) != DSP_OK) {
            dsp_destroy(active); dsp_destroy(incoming); return 108;
        }
        for (int i = 0; i < nframes * 2; ++i) {
            if (!std::isfinite(out_a[i]) || !std::isfinite(out_b[i])) {
                dsp_destroy(active); dsp_destroy(incoming); return 109;
            }
        }
    }

    // A route/track reset must leave each engine in a finite, dry state.
    if (dsp_reset(active) != DSP_OK || dsp_reset(incoming) != DSP_OK) {
        dsp_destroy(active); dsp_destroy(incoming); return 110;
    }
    std::fill(in_a.begin(), in_a.end(), 0.f);
    std::fill(in_b.begin(), in_b.end(), 0.f);
    if (dsp_process(active, in_a.data(), out_a.data(), 512) != DSP_OK ||
        dsp_process(incoming, in_b.data(), out_b.data(), 512) != DSP_OK) {
        dsp_destroy(active); dsp_destroy(incoming); return 111;
    }
    for (int i = 0; i < 1024; ++i) {
        if (!std::isfinite(out_a[i]) || !std::isfinite(out_b[i]) ||
            std::fabs(out_a[i]) > 1e-7f || std::fabs(out_b[i]) > 1e-7f) {
            dsp_destroy(active); dsp_destroy(incoming); return 112;
        }
    }

    dsp_destroy(active);
    dsp_destroy(incoming);
    return 0;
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

    // Two independently processed decks can be equal-power crossfaded while
    // the incoming deck receives rapid plan changes. Vary block sizes to
    // exercise non-aligned callback boundaries and preserve filter state.
    DspEngine* incoming = dsp_create(&cfg);
    if (!incoming) return fail(19);
    float incoming_gains[DSP_EQ_MAX_BANDS]{};
    incoming_gains[22] = 3.f;
    if (dsp_adaptive_eq_set_gains(incoming, incoming_gains,
                                  DSP_EQ_MAX_BANDS) != DSP_OK ||
        dsp_adaptive_eq_enable(incoming, 1) != DSP_OK) return fail(20);
    // Restore a distinct active-deck plan so both processors are wet during
    // the overlap; updates to the incoming deck must remain isolated.
    std::fill(std::begin(gains), std::end(gains), 0.f);
    gains[17] = 2.f;
    if (dsp_adaptive_eq_set_gains(engine, gains, DSP_EQ_MAX_BANDS) != DSP_OK ||
        dsp_adaptive_eq_enable(engine, 1) != DSP_OK) return fail(30);
    constexpr int max_crossfade_block = 512;
    std::vector<float> deck_a(max_crossfade_block * 2);
    std::vector<float> deck_b(max_crossfade_block * 2);
    std::vector<float> out_a(max_crossfade_block * 2);
    std::vector<float> out_b(max_crossfade_block * 2);
    const int block_sizes[] = {1, 17, 64, 127, 255, 511, 512, 31, 96};
    constexpr int crossfade_blocks = 90;
    int crossfade_frame = 0;
    int total_crossfade_frames = 0;
    for (int size : block_sizes) total_crossfade_frames += size;
    total_crossfade_frames *= 10;
    float mixed_previous = 0.f;
    float crossfade_maximum_step = 0.f;
    float crossfade_peak = 0.f;
    int pass = 0;
    for (int cycle = 0; cycle < 10; ++cycle) {
        for (int block : block_sizes) {
            // Re-publish the incoming plan during the overlap. The active
            // deck's independent plan must not be changed by this update.
            if ((pass % 4) == 0) {
                std::fill(std::begin(incoming_gains),
                          std::end(incoming_gains), 0.f);
                incoming_gains[(pass / 4) % 2 == 0 ? 22 : 8] =
                    (pass / 8) % 2 == 0 ? 3.f : -2.f;
                if (dsp_adaptive_eq_set_gains(incoming, incoming_gains,
                                              DSP_EQ_MAX_BANDS) != DSP_OK)
                    return fail(24);
                if (dsp_adaptive_eq_enable(incoming, 1) != DSP_OK)
                    return fail(25);
            }
            for (int i = 0; i < block; ++i) {
                const int n = crossfade_frame + i;
                deck_a[i * 2] = deck_a[i * 2 + 1] =
                    static_cast<float>(0.05 * std::sin(
                        2.0 * 3.14159265358979323846 * 440.0 * n / 48000.0));
                deck_b[i * 2] = deck_b[i * 2 + 1] =
                    static_cast<float>(0.05 * std::sin(
                        2.0 * 3.14159265358979323846 * 880.0 * n / 48000.0));
            }
            if (dsp_process(engine, deck_a.data(), out_a.data(), block) != DSP_OK ||
                dsp_process(incoming, deck_b.data(), out_b.data(), block) != DSP_OK)
                return fail(21);
            for (int i = 0; i < block; ++i) {
                const double progress = std::min(1.0,
                    static_cast<double>(crossfade_frame + i) /
                    static_cast<double>(total_crossfade_frames - 1));
                const double angle = progress * 1.5707963267948966;
                const float mixed = static_cast<float>(
                    std::cos(angle) * out_a[i * 2] +
                    std::sin(angle) * out_b[i * 2]);
                if (!std::isfinite(mixed)) return fail(22);
                crossfade_peak = std::max(crossfade_peak, std::fabs(mixed));
                crossfade_maximum_step = std::max(
                    crossfade_maximum_step, std::fabs(mixed - mixed_previous));
                mixed_previous = mixed;
            }
            crossfade_frame += block;
            ++pass;
        }
    }
    if (!(crossfade_maximum_step < 0.08f)) return fail(23);
    if (!(crossfade_peak < 0.20f)) return fail(26);

    // Disabling the incoming deck during overlap must still produce a smooth
    // wet-to-dry transition without affecting the active deck's processing.
    if (dsp_adaptive_eq_enable(incoming, 0) != DSP_OK) return fail(27);
    for (int block : block_sizes) {
        for (int i = 0; i < block; ++i) {
            const int n = crossfade_frame + i;
            deck_a[i * 2] = deck_a[i * 2 + 1] =
                static_cast<float>(0.05 * std::sin(
                    2.0 * 3.14159265358979323846 * 440.0 * n / 48000.0));
            deck_b[i * 2] = deck_b[i * 2 + 1] =
                static_cast<float>(0.05 * std::sin(
                    2.0 * 3.14159265358979323846 * 880.0 * n / 48000.0));
        }
        if (dsp_process(engine, deck_a.data(), out_a.data(), block) != DSP_OK ||
            dsp_process(incoming, deck_b.data(), out_b.data(), block) != DSP_OK)
            return fail(28);
        for (int i = 0; i < block; ++i) {
            if (!std::isfinite(out_a[i * 2]) ||
                !std::isfinite(out_b[i * 2])) return fail(29);
        }
        crossfade_frame += block;
    }
    dsp_destroy(incoming);

    // Zero milliseconds is an explicit immediate-transition override.
    if (dsp_adaptive_eq_set_transition_ms(engine, 0.f) != DSP_OK ||
        std::fabs(dsp_adaptive_eq_get_transition_ms(engine)) > 1e-6f)
        return fail(14);
    dsp_destroy(engine);
    const int stress_result = run_crossfade_stress();
    if (stress_result != 0) return fail(stress_result);
    return 0;
}
