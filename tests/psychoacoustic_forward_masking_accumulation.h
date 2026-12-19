#ifndef PSYCHOACOUSTIC_FORWARD_MASKING_ACCUMULATION_H
#define PSYCHOACOUSTIC_FORWARD_MASKING_ACCUMULATION_H
#include <cstddef>
#include <cstdint>
namespace dsp::psychoacoustic::research {
constexpr std::size_t kMaximumForwardMaskers = 8u;
enum class ForwardMaskingAccumulationOrder : std::uint8_t { sum_then_compress, compress_then_sum };
enum class ForwardMaskingAccumulationStatus : std::uint8_t { valid, invalid_input, numerical_failure };
struct ForwardMaskingAccumulationInput { double contributions[kMaximumForwardMaskers]{}; std::size_t contribution_count = 0u; };
struct ForwardMaskingAccumulationConfig {
    ForwardMaskingAccumulationOrder order = ForwardMaskingAccumulationOrder::sum_then_compress;
    double reference_power = 1.0;
    double exponent = 1.0;
};
struct ForwardMaskingAccumulationEstimate {
    ForwardMaskingAccumulationStatus status = ForwardMaskingAccumulationStatus::invalid_input;
    double accumulated_excess_power = 0.0;
};

// A contribution interval is accepted only after its event pair has been
// resolved as forward masking. Ambiguous/simultaneous pairs must not be
// silently omitted or represented as zero.
struct ForwardMaskingContributionInterval {
    double minimum_excess_power = 0.0;
    double maximum_excess_power = 0.0;
};
struct ForwardMaskingAccumulationBoundsInput {
    ForwardMaskingContributionInterval contributions[kMaximumForwardMaskers]{};
    std::size_t contribution_count = 0u;
};
struct ForwardMaskingAccumulationBoundsEstimate {
    ForwardMaskingAccumulationStatus status = ForwardMaskingAccumulationStatus::invalid_input;
    double minimum_accumulated_excess_power = 0.0;
    double maximum_accumulated_excess_power = 0.0;
};
// Monotone endpoint propagation for either candidate accumulation order.
// The interval encloses all combinations; it does not assume independence.
bool accumulate_forward_masker_bounds(
    const ForwardMaskingAccumulationBoundsInput& input,
    const ForwardMaskingAccumulationConfig& config,
    ForwardMaskingAccumulationBoundsEstimate& output) noexcept;
// Offline/worker-side bounded research operation. Never sums dB values.
bool accumulate_forward_maskers(const ForwardMaskingAccumulationInput& input,
    const ForwardMaskingAccumulationConfig& config,
    ForwardMaskingAccumulationEstimate& output) noexcept;
}
#endif
