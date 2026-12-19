#ifndef PSYCHOACOUSTIC_TEMPORAL_MASKING_BATCH_H
#define PSYCHOACOUSTIC_TEMPORAL_MASKING_BATCH_H
#include "psychoacoustic_temporal_masking_evaluator.h"
#include "psychoacoustic_forward_masking_accumulation.h"
#include "psychoacoustic_backward_masking_accumulation.h"
namespace dsp::psychoacoustic::research {
constexpr std::size_t kMaximumTemporalMaskingPairs = 8u;
struct TemporalMaskingPairInput {
    double masker_power = 0.0;
    double masker_duration_seconds = 0.0;
    TemporalUncertaintyResult timing{};
};
struct TemporalMaskingBatchInput {
    TemporalMaskingPairInput pairs[kMaximumTemporalMaskingPairs]{};
    std::size_t pair_count = 0u;
};
struct TemporalMaskingBatchConfig {
    ForwardMaskingConfig forward_kernel{};
    BackwardMaskingConfig backward_kernel{};
    ForwardMaskingAccumulationConfig forward_accumulation{};
    BackwardMaskingAccumulationConfig backward_accumulation{};
};
enum class TemporalMaskingBatchStatus : unsigned char {
    valid, partial_unresolved, requires_static_model, partial_and_static,
    invalid_input, numerical_failure
};
struct TemporalMaskingBatchResult {
    TemporalMaskingBatchStatus status = TemporalMaskingBatchStatus::invalid_input;
    std::size_t forward_count = 0u;
    std::size_t backward_count = 0u;
    std::size_t outside_support_count = 0u;
    std::size_t ambiguous_count = 0u;
    std::size_t simultaneous_count = 0u;
    ForwardMaskingAccumulationBoundsEstimate forward{};
    BackwardMaskingAccumulationBoundsEstimate backward{};
    // True only when every pair was represented in the temporal aggregate.
    // Simultaneous pairs need the separate static path; ambiguous pairs remain unresolved.
    bool temporal_coverage_complete = false;
};
// Offline/worker-side fixed-capacity orchestration. No pair is silently
// dropped: ambiguous and simultaneous counts make the temporal result partial.
bool evaluate_temporal_masking_batch(
    const TemporalMaskingBatchInput& input,
    const TemporalMaskingBatchConfig& config,
    TemporalMaskingBatchResult& output) noexcept;
}
#endif
