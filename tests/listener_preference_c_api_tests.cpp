#include "dsp_engine.h"
#include <cmath>
#include <cstdio>
#include <limits>
static int fail(int n) { std::fprintf(stderr, "listener_preference_c_api_tests failure at %d\n", n); return n; }
int main() {
    DspListenerPreferenceProfile p{};
    DspListenerPreferenceFeedback f{};
    f.bass_db = 3.f; f.mids_db = 1.f; f.treble_db = -2.f;
    f.loudness_db = 2.f; f.confidence = 1.f;
    if (dsp_listener_preference_validate(&p) != DSP_OK) return fail(1);
    if (dsp_listener_preference_update(&p, &f) != DSP_OK) return fail(2);
    if (!(p.bass_db > 0.f && p.bass_db <= 0.25f) || p.observations != 1) return fail(3);
    const float old = p.bass_db;
    f.confidence = 0.f;
    if (dsp_listener_preference_update(&p, &f) != DSP_ERR_INVALID_ARG || p.bass_db != old) return fail(4);
    f.confidence = 1.f; f.treble_db = std::numeric_limits<float>::quiet_NaN();
    if (dsp_listener_preference_update(&p, &f) != DSP_ERR_INVALID_ARG || p.bass_db != old) return fail(5);
    p.mids_db = 99.f;
    if (dsp_listener_preference_validate(&p) != DSP_ERR_INVALID_ARG) return fail(6);
    dsp_listener_preference_reset(&p);
    if (p.bass_db || p.mids_db || p.treble_db || p.loudness_db || p.confidence || p.observations) return fail(7);
    if (dsp_listener_preference_update(nullptr, &f) != DSP_ERR_INVALID_ARG) return fail(8);
    dsp_listener_preference_reset(nullptr);
    return 0;
}
