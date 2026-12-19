#include "psychoacoustic_binaural_synthetic.h"

#include <cmath>

namespace dsp::psychoacoustic::research {
namespace {
constexpr double kTwoPi = 6.283185307179586476925286766559;
}

bool generate_binaural_sine_pair(
    float* left, float* right, std::size_t frame_count,
    double sample_rate_hz, double frequency_hz, double amplitude,
    double interaural_phase_radians) noexcept {
    if (left == nullptr || right == nullptr || frame_count == 0u ||
        !std::isfinite(sample_rate_hz) || sample_rate_hz <= 0.0 ||
        !std::isfinite(frequency_hz) || frequency_hz <= 0.0 ||
        frequency_hz >= 0.5 * sample_rate_hz ||
        !std::isfinite(amplitude) || amplitude < 0.0 || amplitude > 1.0 ||
        !std::isfinite(interaural_phase_radians)) {
        return false;
    }

    for (std::size_t i = 0; i < frame_count; ++i) {
        const double phase = kTwoPi * frequency_hz *
            (static_cast<double>(i) / sample_rate_hz);
        left[i] = static_cast<float>(amplitude * std::sin(phase));
        right[i] = static_cast<float>(
            amplitude * std::sin(phase + interaural_phase_radians));
    }
    return true;
}

} // namespace dsp::psychoacoustic::research
