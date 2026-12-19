#pragma once
#include "psychoacoustic_spreading_contract.h"
#include <array>
#include <cmath>
#include <cstddef>

namespace psychic::psychoacoustic::research {

// Fixed-capacity research adapter; offline/worker-side only. Not linked into
// dsp_engine and not certified for an audio callback.
constexpr double kPeaqPowerExponent = 0.4;
constexpr std::uint32_t kPeaqSpreadingFamilyId = 0x50454151u;
constexpr std::uint32_t kPeaqSpreadingVersion = 1;

struct PeaqBoundedOutput final {
    ContractStatus status = ContractStatus::invalid_model;
    std::size_t count = 0;
    // Row-major target x masker; only the active count x count region is used.
    std::array<double, kMaxSpreadingBands * kMaxSpreadingBands> spreading{};
    std::array<double, kMaxSpreadingBands> excitation{};
};

inline double peaq_raw_spreading_power(
    const BarkGrid& grid, std::size_t target, std::size_t masker,
    double masker_energy) noexcept {
    const double delta = grid.centres[target] - grid.centres[masker];
    const double slope_db = target <= masker
        ? 27.0
        : -24.0 - 230.0 / grid.centre_frequencies_hz[masker]
              + 2.0 * std::log10(masker_energy);
    return std::pow(10.0, (slope_db * delta) / 10.0);
}

inline ContractStatus compute_peaq_bounded(
    const ModelContract<LevelDomain::peaq_calibrated_energy,
                        LevelDomain::peaq_calibrated_energy>& model,
    const BarkGrid& grid,
    const std::array<MaskerDescriptor<LevelDomain::peaq_calibrated_energy>,
                     kMaxSpreadingBands>& maskers,
    PeaqBoundedOutput& output) noexcept {
    output = {};
    if (model.family_id != kPeaqSpreadingFamilyId ||
        model.version != kPeaqSpreadingVersion || !model.requires_calibration ||
        model.expected_calibration_profile_id == 0 ||
        model.mapping != BarkMapping::peaq_asinh_650)
        return output.status = ContractStatus::invalid_model;
    if (grid.count < 2 || grid.count > kMaxSpreadingBands)
        return output.status = ContractStatus::invalid_geometry;

    const double width = grid.upper_edges[0] - grid.lower_edges[0];
    for (std::size_t i = 0; i < grid.count; ++i) {
        if (std::abs((grid.upper_edges[i] - grid.lower_edges[i]) - width) >
                1e-10 ||
            (i > 0 && std::abs((grid.centres[i] - grid.centres[i - 1]) -
                               width) > 1e-10))
            return output.status = ContractStatus::invalid_geometry;
        const auto status = validate_single_masker_request(
            model, grid, maskers[i]);
        if (status != ContractStatus::valid)
            return output.status = status;
        if (maskers[i].source_index != i || maskers[i].level.value <= 0.0)
            return output.status = ContractStatus::invalid_level;
    }

    const std::size_t n = grid.count;
    std::array<double, kMaxSpreadingBands> unit_areas{};
    for (std::size_t source = 0; source < n; ++source) {
        double area = 0.0;
        for (std::size_t target = 0; target < n; ++target) {
            const double raw = peaq_raw_spreading_power(
                grid, target, source, maskers[source].level.value);
            if (!std::isfinite(raw) || raw < 0.0)
                return output.status = ContractStatus::numerical_failure;
            area += raw * width;
        }
        if (!std::isfinite(area) || area <= 0.0)
            return output.status = ContractStatus::numerical_failure;
        for (std::size_t target = 0; target < n; ++target) {
            const double value = peaq_raw_spreading_power(
                grid, target, source, maskers[source].level.value) / area;
            if (!std::isfinite(value) || value < 0.0)
                return output.status = ContractStatus::numerical_failure;
            output.spreading[target * n + source] = value;
        }

        for (std::size_t target = 0; target < n; ++target)
            unit_areas[source] += peaq_raw_spreading_power(
                grid, target, source, 1.0) * width;
        if (!std::isfinite(unit_areas[source]) || unit_areas[source] <= 0.0)
            return output.status = ContractStatus::numerical_failure;
    }

    std::array<double, kMaxSpreadingBands> reference_norm{};
    for (std::size_t target = 0; target < n; ++target) {
        double reference_sum = 0.0;
        for (std::size_t source = 0; source < n; ++source) {
            const double unit_value = peaq_raw_spreading_power(
                grid, target, source, 1.0) / unit_areas[source];
            reference_sum += std::pow(unit_value, kPeaqPowerExponent);
        }
        reference_norm[target] =
            std::pow(reference_sum, 1.0 / kPeaqPowerExponent);
        if (!std::isfinite(reference_norm[target]) ||
            reference_norm[target] <= 0.0)
            return output.status = ContractStatus::numerical_failure;
    }

    for (std::size_t target = 0; target < n; ++target) {
        double sum = 0.0;
        for (std::size_t source = 0; source < n; ++source) {
            const double term = maskers[source].level.value *
                                output.spreading[target * n + source];
            sum += std::pow(term, kPeaqPowerExponent);
        }
        output.excitation[target] =
            std::pow(sum, 1.0 / kPeaqPowerExponent) /
            reference_norm[target];
        if (!std::isfinite(output.excitation[target]) ||
            output.excitation[target] < 0.0)
            return output.status = ContractStatus::numerical_failure;
    }

    output.count = n;
    return output.status = ContractStatus::valid;
}

} // namespace psychic::psychoacoustic::research
