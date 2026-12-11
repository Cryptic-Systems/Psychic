#include "core/listener_preference.h"
#include <cmath>
#include <cstdio>
#include <limits>
using namespace dsp;
static int fail(int n) { std::fprintf(stderr, "listener_preference_tests failure at check %d\n", n); return n; }
int main() {
    ListenerPreferenceProfile profile{};
    ListenerPreferenceFeedback feedback{};
    feedback.bass_db = 3.f; feedback.mids_db = 1.5f;
    feedback.treble_db = -1.f; feedback.loudness_db = 2.f;
    if (!ListenerPreferenceLearner::update(profile, feedback)) return fail(1);
    if (!(profile.bass_db > 0.f && profile.bass_db <= 0.25f)) return fail(2);
    if (!(profile.mids_db > 0.f && profile.mids_db <= 0.25f)) return fail(3);
    if (!(profile.treble_db < 0.f && profile.treble_db >= -0.25f)) return fail(4);
    if (profile.observations != 1 || profile.confidence <= 0.f) return fail(5);
    for (int i = 0; i < 1000; ++i)
        if (!ListenerPreferenceLearner::update(profile, feedback)) return fail(6);
    if (std::fabs(profile.bass_db - 3.f) > 0.01f) return fail(7);
    if (profile.bass_db > ListenerPreferenceLearner::kMaximumPreferenceDb) return fail(8);
    const float before = profile.bass_db;
    feedback.confidence = 0.f;
    if (ListenerPreferenceLearner::update(profile, feedback) || profile.bass_db != before) return fail(9);
    feedback.confidence = 1.f;
    feedback.treble_db = std::numeric_limits<float>::quiet_NaN();
    if (ListenerPreferenceLearner::update(profile, feedback) || profile.bass_db != before) return fail(10);
    auto corrupt = profile;
    corrupt.mids_db = std::numeric_limits<float>::infinity();
    if (ListenerPreferenceLearner::update(corrupt, ListenerPreferenceFeedback{})) return fail(11);
    ListenerPreferenceLearner::reset(profile);
    if (profile.bass_db != 0.f || profile.mids_db != 0.f || profile.treble_db != 0.f ||
        profile.loudness_db != 0.f || profile.confidence != 0.f || profile.observations != 0) return fail(12);
    return 0;
}
