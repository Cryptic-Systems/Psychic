#ifndef PSYCHOACOUSTIC_BACKWARD_MASKING_H
#define PSYCHOACOUSTIC_BACKWARD_MASKING_H

#include <cstddef>
#include <cstdint>

namespace dsp::psychoacoustic::research {

constexpr std::size_t kMaximumBackwardMaskingTerms = 4u;

enum class BackwardMaskingStatus : std::uint8_t {
    valid,
    outside_support,
    invalid_input,
    numerical_failure
};

struct BackwardMaskingTerm {
    double weight = 0.0;
    double time_constant_seconds = 0.0;
};

struct BackwardMaskingConfig {
    BackwardMaskingTerm terms[kMaximumBackwardMaskingTerms]{};
    std::size_t term_count = 0u;
    // Maximum interval from probe offset to the later masker onset.
    double maximum_lead_seconds = 0.0;
};

struct BackwardMaskingInput {
    // Caller-declared linear-power domain; no SPL/dBFS interpretation implied.
    double masker_power = 0.0;
    // Non-negative interval: probe ends before the later masker begins.
    double probe_to_masker_gap_seconds = 0.0;
};

struct BackwardMaskingEstimate {
    BackwardMaskingStatus status = BackwardMaskingStatus::invalid_input;
    double excess_masking_power = 0.0;
    double normalized_kernel_value = 0.0;
};

// Offline/worker-side research candidate. Independent of forward masking;
// coefficients are uncalibrated and do not represent audibility thresholds.
bool estimate_backward_masking(
    const BackwardMaskingInput& input,
    const BackwardMaskingConfig& config,
    BackwardMaskingEstimate& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
