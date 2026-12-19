#pragma once

#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <type_traits>

namespace psychic::psychoacoustic::research {

constexpr std::size_t kMaxSpreadingBands = 128;

enum class LevelDomain : std::uint8_t {
    normalized_digital_power,
    calibrated_db_spl,
    peaq_calibrated_energy
};

enum class BarkMapping : std::uint8_t {
    zwicker_psychic,
    peaq_asinh_650
};

enum class ContractStatus : std::uint8_t {
    valid,
    invalid_model,
    invalid_geometry,
    unsupported_domain,
    unsupported_frequency,
    invalid_calibration,
    invalid_level,
    numerical_failure,
    not_observable
};

template <LevelDomain Domain>
struct TaggedLevel final {
    double value = 0.0;
    // Zero means no calibration identity is attached. For calibrated domains,
    // a nonzero identity must refer to a separately validated immutable profile.
    std::uint64_t calibration_profile_id = 0;
};

struct BarkGrid final {
    BarkMapping mapping = BarkMapping::zwicker_psychic;
    std::size_t count = 0;
    std::array<double, kMaxSpreadingBands> centres{};
    std::array<double, kMaxSpreadingBands> lower_edges{};
    std::array<double, kMaxSpreadingBands> upper_edges{};
    std::array<double, kMaxSpreadingBands> centre_frequencies_hz{};
};

enum class CalibrationEvidenceStatus : std::uint8_t {
    absent,
    valid,
    stale,
    incompatible,
    unconfirmed
};

template <LevelDomain Domain>
struct MaskerDescriptor final {
    std::size_t source_index = 0;
    TaggedLevel<Domain> level{};
    bool source_valid = false;
    CalibrationEvidenceStatus calibration_status =
        CalibrationEvidenceStatus::absent;
};

template <LevelDomain InputDomain, LevelDomain OutputDomain>
struct ModelContract final {
    std::uint32_t family_id = 0;
    std::uint32_t version = 0;
    BarkMapping mapping = BarkMapping::zwicker_psychic;
    double minimum_frequency_hz = 0.0;
    double maximum_frequency_hz = 0.0;
    double minimum_level = 0.0;
    double maximum_level = 0.0;
    bool requires_calibration = false;
    std::uint64_t expected_calibration_profile_id = 0;
};

template <LevelDomain OutputDomain>
struct SpreadingResult final {
    ContractStatus status = ContractStatus::invalid_model;
    std::size_t target_count = 0;
    std::array<double, kMaxSpreadingBands> contributions{};
};

template <LevelDomain InputDomain, LevelDomain OutputDomain>
ContractStatus validate_single_masker_request(
    const ModelContract<InputDomain, OutputDomain>& model,
    const BarkGrid& grid,
    const MaskerDescriptor<InputDomain>& masker) noexcept {
    if (model.family_id == 0 || model.version == 0 ||
        !std::isfinite(model.minimum_frequency_hz) ||
        !std::isfinite(model.maximum_frequency_hz) ||
        model.minimum_frequency_hz <= 0.0 ||
        model.maximum_frequency_hz < model.minimum_frequency_hz ||
        !std::isfinite(model.minimum_level) ||
        !std::isfinite(model.maximum_level) ||
        model.maximum_level < model.minimum_level) {
        return ContractStatus::invalid_model;
    }
    if (grid.count == 0 || grid.count > kMaxSpreadingBands ||
        grid.mapping != model.mapping || masker.source_index >= grid.count) {
        return ContractStatus::invalid_geometry;
    }
    for (std::size_t i = 0; i < grid.count; ++i) {
        if (!std::isfinite(grid.centres[i]) ||
            !std::isfinite(grid.lower_edges[i]) ||
            !std::isfinite(grid.upper_edges[i]) ||
            !std::isfinite(grid.centre_frequencies_hz[i]) ||
            grid.lower_edges[i] >= grid.upper_edges[i] ||
            grid.centres[i] < grid.lower_edges[i] ||
            grid.centres[i] > grid.upper_edges[i] ||
            grid.centre_frequencies_hz[i] <= 0.0 ||
            (i > 0 && (grid.centres[i] <= grid.centres[i - 1] ||
                       grid.lower_edges[i] < grid.upper_edges[i - 1]))) {
            return ContractStatus::invalid_geometry;
        }
    }
    if (!masker.source_valid) return ContractStatus::not_observable;
    if (model.requires_calibration &&
        (masker.calibration_status != CalibrationEvidenceStatus::valid ||
         masker.level.calibration_profile_id == 0 ||
         model.expected_calibration_profile_id == 0 ||
         masker.level.calibration_profile_id !=
             model.expected_calibration_profile_id)) {
        return ContractStatus::invalid_calibration;
    }
    const double frequency = grid.centre_frequencies_hz[masker.source_index];
    if (!std::isfinite(frequency) ||
        frequency < model.minimum_frequency_hz ||
        frequency > model.maximum_frequency_hz) {
        return ContractStatus::unsupported_frequency;
    }
    if (!std::isfinite(masker.level.value) ||
        masker.level.value < model.minimum_level ||
        masker.level.value > model.maximum_level) {
        return ContractStatus::invalid_level;
    }
    return ContractStatus::valid;
}

static_assert(!std::is_convertible_v<
    TaggedLevel<LevelDomain::normalized_digital_power>,
    TaggedLevel<LevelDomain::calibrated_db_spl>>);
static_assert(!std::is_convertible_v<
    TaggedLevel<LevelDomain::calibrated_db_spl>,
    TaggedLevel<LevelDomain::peaq_calibrated_energy>>);

} // namespace psychic::psychoacoustic::research
