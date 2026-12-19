#include "psychoacoustic_binaural_input.h"
#include "psychoacoustic_binaural_synthetic.h"

#include <cassert>
#include <cmath>
#include <limits>

using namespace dsp::psychoacoustic::research;

int main() {
    constexpr std::size_t n = 256u;
    float left[n]{};
    float right[n]{};
    assert(generate_binaural_sine_pair(left, right, n, 48000.0,
                                       500.0, 0.5, 0.0));
    BinauralPairedInput input{};
    input.left_samples = left;
    input.right_samples = right;
    input.frame_count = n;
    input.left_sample_rate_hz = 48000.0;
    input.right_sample_rate_hz = 48000.0;
    BinauralInputConfig config{};
    BinauralInputValidation result{};

    assert(validate_binaural_input(input, config, result));
    assert(result.status == BinauralInputStatus::valid);
    assert(result.sample_rate_hz == 48000.0);
    assert(result.signed_interaural_start_offset_seconds == 0.0);
    assert(result.maximum_absolute_alignment_error_seconds == 0.0);

    // A controlled phase offset is preserved as data; this layer does not
    // reinterpret it as a delay or source bearing.
    assert(generate_binaural_sine_pair(left, right, n, 48000.0,
                                       500.0, 0.5, 0.4));
    assert(validate_binaural_input(input, config, result));
    assert(result.status == BinauralInputStatus::valid);

    input.right_start_time_seconds = 2.0e-6;
    assert(validate_binaural_input(input, config, result));
    assert(result.status == BinauralInputStatus::alignment_uncertain);
    assert(result.signed_interaural_start_offset_seconds == 2.0e-6);

    input.right_start_time_seconds = 0.0;
    input.alignment_uncertainty_seconds = 2.0e-6;
    assert(validate_binaural_input(input, config, result));
    assert(result.status == BinauralInputStatus::alignment_uncertain);

    input.alignment_uncertainty_seconds = 0.0;
    input.right_sample_rate_hz = 44100.0;
    assert(!validate_binaural_input(input, config, result));
    assert(result.status == BinauralInputStatus::invalid_input);

    input.right_sample_rate_hz = 48000.0;
    input.left_polarity = BinauralChannelPolarity::unknown;
    assert(!validate_binaural_input(input, config, result));
    input.left_polarity = BinauralChannelPolarity::positive;
    input.right_polarity = BinauralChannelPolarity::inverted;
    assert(validate_binaural_input(input, config, result));
    assert(result.status == BinauralInputStatus::valid);

    input.right_polarity = BinauralChannelPolarity::positive;
    right[17] = std::numeric_limits<float>::quiet_NaN();
    assert(!validate_binaural_input(input, config, result));
    right[17] = 0.0f;

    input.left_samples = nullptr;
    assert(!validate_binaural_input(input, config, result));
    input.left_samples = left;
    input.frame_count = 1u;
    assert(!validate_binaural_input(input, config, result));
    input.frame_count = n;

    assert(!generate_binaural_sine_pair(left, right, n, 48000.0,
                                        24000.0, 0.5, 0.0));
    assert(!generate_binaural_sine_pair(left, right, n, 48000.0,
                                        500.0, 1.5, 0.0));
    assert(!generate_binaural_sine_pair(nullptr, right, n, 48000.0,
                                        500.0, 0.5, 0.0));
    return 0;
}
