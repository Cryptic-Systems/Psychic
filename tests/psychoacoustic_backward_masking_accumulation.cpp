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
        if (config.order == BackwardMaskingAccumulationOrder::sum_then_compress) {
            linear_sum += contribution;
            if (!std::isfinite(linear_sum)) {
                output.status = BackwardMaskingAccumulationStatus::numerical_failure;
                return false;
            }
        } else {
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

bool accumulate_backward_masker_bounds(
    const BackwardMaskingAccumulationBoundsInput& input,
    const BackwardMaskingAccumulationConfig& config,
    BackwardMaskingAccumulationBoundsEstimate& output) noexcept {
    output = BackwardMaskingAccumulationBoundsEstimate{};
    if (input.contribution_count == 0u ||
        input.contribution_count > kMaximumBackwardMaskers ||
        !std::isfinite(config.reference_power) || config.reference_power <= 0.0 ||
        !std::isfinite(config.exponent) || config.exponent <= 0.0 ||
        config.exponent > 1.0 ||
        (config.order != BackwardMaskingAccumulationOrder::sum_then_compress &&
         config.order != BackwardMaskingAccumulationOrder::compress_then_sum)) {
        output.status = BackwardMaskingAccumulationStatus::invalid_input;
        return false;
    }

    double minimum_sum = 0.0, maximum_sum = 0.0;
    double compressed_minimum_sum = 0.0, compressed_maximum_sum = 0.0;
    for (std::size_t i = 0; i < input.contribution_count; ++i) {
        const auto& interval = input.contributions[i];
        if (!std::isfinite(interval.minimum_excess_power) ||
            !std::isfinite(interval.maximum_excess_power) ||
            interval.minimum_excess_power < 0.0 ||
            interval.maximum_excess_power < interval.minimum_excess_power) {
            output.status = BackwardMaskingAccumulationStatus::invalid_input;
            return false;
        }
        if (config.order == BackwardMaskingAccumulationOrder::sum_then_compress) {
            minimum_sum += interval.minimum_excess_power;
            maximum_sum += interval.maximum_excess_power;
            if (!std::isfinite(minimum_sum) || !std::isfinite(maximum_sum)) {
                output.status = BackwardMaskingAccumulationStatus::numerical_failure;
                return false;
            }
        } else {
            double compressed_minimum = 0.0, compressed_maximum = 0.0;
            if (!compress_power(interval.minimum_excess_power, config.reference_power,
                                config.exponent, compressed_minimum) ||
                !compress_power(interval.maximum_excess_power, config.reference_power,
                                config.exponent, compressed_maximum)) {
                output.status = BackwardMaskingAccumulationStatus::numerical_failure;
                return false;
            }
            compressed_minimum_sum += compressed_minimum;
            compressed_maximum_sum += compressed_maximum;
            if (!std::isfinite(compressed_minimum_sum) ||
                !std::isfinite(compressed_maximum_sum)) {
                output.status = BackwardMaskingAccumulationStatus::numerical_failure;
                return false;
            }
        }
    }

    if (config.order == BackwardMaskingAccumulationOrder::sum_then_compress) {
        if (!compress_power(minimum_sum, config.reference_power, config.exponent,
                            output.minimum_accumulated_excess_power) ||
            !compress_power(maximum_sum, config.reference_power, config.exponent,
                            output.maximum_accumulated_excess_power)) {
            output.status = BackwardMaskingAccumulationStatus::numerical_failure;
            return false;
        }
    } else {
        output.minimum_accumulated_excess_power = compressed_minimum_sum;
        output.maximum_accumulated_excess_power = compressed_maximum_sum;
    }

    output.status = BackwardMaskingAccumulationStatus::valid;
    return true;
}

} // namespace dsp::psychoacoustic::research
