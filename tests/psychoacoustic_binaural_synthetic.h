#ifndef PSYCHOACOUSTIC_BINAURAL_SYNTHETIC_H
#define PSYCHOACOUSTIC_BINAURAL_SYNTHETIC_H

#include <cstddef>

namespace dsp::psychoacoustic::research {

// Deterministic test-only fixture helpers. Caller owns fixed-size buffers.
bool generate_binaural_sine_pair(
    float* left, float* right, std::size_t frame_count,
    double sample_rate_hz, double frequency_hz, double amplitude,
    double interaural_phase_radians) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
