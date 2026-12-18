#include "psychoacoustic_backward_masking_accumulation.h"

#include <cmath>

namespace dsp::psychoacoustic::research {
namespace {

bool compress_power(double power, double reference, double exponent,
                    double& output) noexcept {
    if (power == 0.0) {
        output = 0.0;
        return true;
    }
    const double log_result = std::log(reference) +
        exponent * (std::log(power) - std::log(reference));
    output = std::exp(log_result);
    return std::isfinite(output) && output >= 0.0;
}

} // namespace

bool accumulate_backward_maskers(
    const BackwardMaskingAccumulationInput& input,
    const BackwardMaskingAccumulationConfig& config,
    BackwardMaskingAccumulationEstimate& output) noexcept {
    output = BackwardMaskingAccumulationEstimate{};

    if (input.contribution_count == 0u ||
        input.contribution_count > kMaximumBackwardMaskers ||
        !std::isfinite(config.reference_power) ||
        config.reference_power <= 0.0 ||
        !std::isfinite(config.exponent) ||
        config.exponent <= 0.0 || config.exponent > 1.0 ||
        (config.order != BackwardMaskingAccumulationOrder::sum_then_compress &&
         config.order != BackwardMaskingAccumulationOrder::compress_then_sum)) {
        output.status = BackwardMaskingAccumulationStatus::invalid_input;
        return false;
    }

    double linear_sum = 0.0;
    double compressed_sum = 0.0;
    for (std::size_t i = 0; i < input.contribution_count; ++i) {
        const double contribution = input.contributions[i];
        if (!std::isfinite(contribution) || contribution < 0.0) {
            output.status = BackwardMaskingAccumulationStatus::invalid_input;
            return false;
        }
        linear_sum += contribution;
        if (!std::isfinite(linear_sum)) {
            output.status = BackwardMaskingAccumulationStatus::numerical_failure;
            return false;
        }
        if (config.order == BackwardMaskingAccumulationOrder::compress_then_sum) {
            double compressed = 0.0;
            if (!compress_power(contribution, config.reference_power,
                                config.exponent, compressed)) {
                output.status = BackwardMaskingAccumulationStatus::numerical_failure;
                return false;
            }
            compressed_sum += compressed;
            if (!std::isfinite(compressed_sum)) {
                output.status = BackwardMaskingAccumulationStatus::numerical_failure;
                return false;
            }
        }
    }

    if (config.order == BackwardMaskingAccumulationOrder::sum_then_compress) {
        if (!compress_power(linear_sum, config.reference_power,
                            config.exponent, output.accumulated_excess_power)) {
            output.status = BackwardMaskingAccumulationStatus::numerical_failure;
            return false;
        }
    } else {
        output.accumulated_excess_power = compressed_sum;
    }

    output.status = BackwardMaskingAccumulationStatus::valid;
    return true;
}

} // namespace dsp::psychoacoustic::research
