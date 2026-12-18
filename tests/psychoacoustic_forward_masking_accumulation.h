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
// Offline/worker-side bounded research operation. Never sums dB values.
bool accumulate_forward_maskers(const ForwardMaskingAccumulationInput& input,
    const ForwardMaskingAccumulationConfig& config,
    ForwardMaskingAccumulationEstimate& output) noexcept;
}
#endif
