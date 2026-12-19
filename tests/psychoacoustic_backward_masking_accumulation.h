#ifndef PSYCHOACOUSTIC_BACKWARD_MASKING_ACCUMULATION_H
#define PSYCHOACOUSTIC_BACKWARD_MASKING_ACCUMULATION_H

#include <cstddef>
#include <cstdint>

namespace dsp::psychoacoustic::research {

constexpr std::size_t kMaximumBackwardMaskers = 8u;

enum class BackwardMaskingAccumulationOrder : std::uint8_t {
    sum_then_compress,
    compress_then_sum
};

enum class BackwardMaskingAccumulationStatus : std::uint8_t {
    valid,
    invalid_input,
    numerical_failure
};

struct BackwardMaskingAccumulationInput {
    double contributions[kMaximumBackwardMaskers]{};
    std::size_t contribution_count = 0u;
};

struct BackwardMaskingAccumulationConfig {
    BackwardMaskingAccumulationOrder order =
        BackwardMaskingAccumulationOrder::sum_then_compress;
    // Reference and contributions share the same declared linear-power domain.
    double reference_power = 1.0;
    // Candidate compressive exponent; 1.0 is the linear identity.
    double exponent = 1.0;
};

struct BackwardMaskingAccumulationEstimate {
    BackwardMaskingAccumulationStatus status =
        BackwardMaskingAccumulationStatus::invalid_input;
    double accumulated_excess_power = 0.0;
};

struct BackwardMaskingContributionInterval {
    double minimum_excess_power = 0.0;
    double maximum_excess_power = 0.0;
};
struct BackwardMaskingAccumulationBoundsInput {
    BackwardMaskingContributionInterval contributions[kMaximumBackwardMaskers]{};
    std::size_t contribution_count = 0u;
};
struct BackwardMaskingAccumulationBoundsEstimate {
    BackwardMaskingAccumulationStatus status = BackwardMaskingAccumulationStatus::invalid_input;
    double minimum_accumulated_excess_power = 0.0;
    double maximum_accumulated_excess_power = 0.0;
};
// Only guaranteed-backward event pairs belong in this typed input.
bool accumulate_backward_masker_bounds(
    const BackwardMaskingAccumulationBoundsInput& input,
    const BackwardMaskingAccumulationConfig& config,
    BackwardMaskingAccumulationBoundsEstimate& output) noexcept;

// Offline/worker-side bounded research operation. No dB-domain summation.
bool accumulate_backward_maskers(
    const BackwardMaskingAccumulationInput& input,
    const BackwardMaskingAccumulationConfig& config,
    BackwardMaskingAccumulationEstimate& output) noexcept;

} // namespace dsp::psychoacoustic::research

#endif
