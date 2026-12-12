#include "core/harmonic_virtual_bass_policy.h"
#include "core/resonate_ext.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

using namespace dsp;

static int failures = 0;
#define CHECK(x) do { if (!(x)) { std::fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #x); ++failures; } } while (0)

static BassCharacterReport deep_sub() {
    BassCharacterReport r{};
    r.character = BassCharacter::DeepSubDominant;
    r.confidence = 0.88f;
    r.sufficient_data = true;
    return r;
}

static OutputDeviceProfile phone() {
    OutputDeviceProfile p{};
    p.kind = OutputDeviceKind::PhoneSpeaker;
    p.classification_confidence = 0.99f;
    p.max_bass_enhancement_db = 0.5f;
    return p;
}

static float sine_amplitude(const std::vector<float>& x, float frequency,
                            float sample_rate) {
    double real = 0.0, imag = 0.0;
    for (std::size_t i = 0; i < x.size(); ++i) {
        const double phase = 2.0 * 3.14159265358979323846 *
            frequency * static_cast<double>(i) / sample_rate;
        real += x[i] * std::cos(phase);
        imag -= x[i] * std::sin(phase);
    }
    return static_cast<float>(2.0 * std::sqrt(real * real + imag * imag) /
                              static_cast<double>(x.size()));
}

static void test_policy_gates() {
    auto bass = deep_sub();
    auto device = phone();
    auto d = HarmonicVirtualBassPolicy::plan(bass, device, true, 1.f, 3.f);
    CHECK(d.enabled);
    CHECK(d.amount > 0.f && d.amount <= 0.45f);
    CHECK(d.reason == HarmonicVirtualBassReason::Active);

    auto unknown = device;
    unknown.kind = OutputDeviceKind::Unknown;
    d = HarmonicVirtualBassPolicy::plan(bass, unknown, true, 1.f, 3.f);
    CHECK(!d.enabled && d.amount == 0.f);
    CHECK(d.reason == HarmonicVirtualBassReason::UnknownDevice);

    auto headphones = device;
    headphones.kind = OutputDeviceKind::BluetoothHeadphones;
    d = HarmonicVirtualBassPolicy::plan(bass, headphones, true, 1.f, 3.f);
    CHECK(!d.enabled);
    CHECK(d.reason == HarmonicVirtualBassReason::UnsupportedDevice);

    auto transient = bass;
    transient.character = BassCharacter::TransientWeighted;
    d = HarmonicVirtualBassPolicy::plan(transient, device, true, 1.f, 3.f);
    CHECK(!d.enabled);
    CHECK(d.reason == HarmonicVirtualBassReason::UnsuitableBassCharacter);

    d = HarmonicVirtualBassPolicy::plan(bass, device, true, 1.f, 0.5f);
    CHECK(!d.enabled);
    CHECK(d.reason == HarmonicVirtualBassReason::InsufficientHeadroom);

    d = HarmonicVirtualBassPolicy::plan(bass, device, false, 1.f, 3.f);
    CHECK(!d.enabled && d.amount == 0.f);
}

static void test_harmonics_are_bounded_and_present() {
    constexpr int frames = 8192;
    constexpr float sr = 48000.f;
    std::vector<float> input(frames), processed(frames);
    for (int i = 0; i < frames; ++i)
        input[static_cast<std::size_t>(i)] =
            0.25f * std::sin(2.f * 3.14159265358979323846f * 55.f * i / sr);

    resonate::SpeakerPath path;
    path.configure(sr, true, 0.45f);
    float* channels[] = {processed.data()};
    std::copy(input.begin(), input.end(), processed.begin());
    path.process_planar(channels, frames, 1);

    for (float sample : processed) {
        CHECK(std::isfinite(sample));
        CHECK(std::fabs(sample) < 0.6f);
    }
    const float third_harmonic = sine_amplitude(processed, 165.f, sr);
    CHECK(third_harmonic > 0.0001f);
}

static void test_amount_updates_do_not_reset_filter_state() {
    constexpr int frames = 1024;
    constexpr float sr = 48000.f;
    std::vector<float> input(frames), whole(frames), split(frames);
    for (int i = 0; i < frames; ++i)
        input[static_cast<std::size_t>(i)] =
            0.2f * std::sin(2.f * 3.14159265358979323846f * 62.f * i / sr);

    resonate::SpeakerPath contiguous, blockwise;
    contiguous.configure(sr, true, 0.35f);
    blockwise.configure(sr, true, 0.35f);
    std::copy(input.begin(), input.end(), whole.begin());
    std::copy(input.begin(), input.end(), split.begin());

    float* whole_ptrs[] = {whole.data()};
    contiguous.process_planar(whole_ptrs, frames, 1);

    float* split_first[] = {split.data()};
    blockwise.process_planar(split_first, frames / 2, 1);
    blockwise.set_amount(0.35f);
    float* split_second[] = {split.data() + frames / 2};
    blockwise.process_planar(split_second, frames / 2, 1);

    for (int i = 0; i < frames; ++i)
        CHECK(std::fabs(whole[static_cast<std::size_t>(i)] -
                        split[static_cast<std::size_t>(i)]) < 1e-6f);
}

static void test_overrange_input_stays_finite() {
    constexpr int frames = 512;
    std::vector<float> samples(frames, 2.5f);
    resonate::SpeakerPath path;
    path.configure(48000.f, true, 1.f);
    float* channels[] = {samples.data()};
    path.process_planar(channels, frames, 1);
    for (float sample : samples) CHECK(std::isfinite(sample));
}

int main() {
    test_policy_gates();
    test_harmonics_are_bounded_and_present();
    test_amount_updates_do_not_reset_filter_state();
    test_overrange_input_stays_finite();
    if (failures) {
        std::fprintf(stderr, "%d harmonic virtual-bass test(s) failed\n", failures);
        return 1;
    }
    std::puts("harmonic_virtual_bass_tests: all checks passed");
    return 0;
}
