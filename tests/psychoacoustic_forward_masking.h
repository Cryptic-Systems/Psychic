#ifndef PSYCHOACOUSTIC_FORWARD_MASKING_H
#define PSYCHOACOUSTIC_FORWARD_MASKING_H

#include <cstddef>
#include <cstdint>

namespace dsp::psychoacoustic::research {

constexpr std::size_t kMaximumForwardMaskingTerms = 4u;

enum class ForwardMaskingStatus : std::uint8_t {
    valid,
    outside_support,
    invalid_input,
    numerical_failure
};

struct ForwardMaskingTerm {
    // Dimensionless contribution weight and recovery time constant in seconds.
    double weight = 0.0;
    double time_constant_seconds = 0.0;
};

struct ForwardMaskingConfig {
    ForwardMaskingTerm terms[kMaximumForwardMaskingTerms]{};
    std::size_t term_count = 0u;
    double maximum_gap_seconds = 0.0;
    // Optional saturating duration sensitivity; zero preserves the original kernel.
    double duration_sensitivity = 0.0;
    double duration_time_constant_seconds = 0.05;
    // Candidate level-dependent recovery; zero disables level modulation.
    double level_recovery_sensitivity = 0.0;
    double level_reference_power = 1.0;
};

struct ForwardMaskingInput {
    // Caller-declared linear-power domain; no SPL/dBFS interpretation is implied.
    double masker_power = 0.0;
    double masker_to_probe_gap_seconds = 0.0;
    double masker_duration_seconds = 0.0;
};

struct ForwardMaskingEstimate {
    ForwardMaskingStatus status = ForwardMaskingStatus::invalid_input;
    // Model contribution in the same linear-power domain as masker_power.
    double excess_masking_power = 0.0;
    double normalized_kernel_value = 0.0;
};

// Offline/worker-side research kernel. Coefficients are uncalibrated parameters,
// not audibility thresholds or perceptual predictions.
bool estimate_forward_masking(
    const ForwardMaskingInput& input,
    const ForwardMaskingConfig& config,
    ForwardMaskingEstimate& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
