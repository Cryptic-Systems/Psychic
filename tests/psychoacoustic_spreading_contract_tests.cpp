#ifdef NDEBUG
#undef NDEBUG
#endif
#include "psychoacoustic_spreading_contract.h"

#include <cassert>
#include <cmath>
#include <type_traits>

using namespace psychic::psychoacoustic::research;

namespace {
void valid_calibrated_request() {
    ModelContract<LevelDomain::calibrated_db_spl,
                  LevelDomain::calibrated_db_spl> model{};
    model.family_id = 1;
    model.version = 1;
    model.mapping = BarkMapping::zwicker_psychic;
    model.minimum_frequency_hz = 80.0;
    model.maximum_frequency_hz = 18000.0;
    model.minimum_level = 0.0;
    model.maximum_level = 120.0;
    model.requires_calibration = true;
    model.expected_calibration_profile_id = 42;

    BarkGrid grid{};
    grid.mapping = BarkMapping::zwicker_psychic;
    grid.count = 3;
    grid.centres[0] = 1.0;
    grid.centres[1] = 2.0;
    grid.centres[2] = 3.0;
    grid.lower_edges[0] = 0.5;
    grid.lower_edges[1] = 1.5;
    grid.lower_edges[2] = 2.5;
    grid.upper_edges[0] = 1.5;
    grid.upper_edges[1] = 2.5;
    grid.upper_edges[2] = 3.5;
    grid.centre_frequencies_hz[0] = 100.0;
    grid.centre_frequencies_hz[1] = 200.0;
    grid.centre_frequencies_hz[2] = 300.0;

    MaskerDescriptor<LevelDomain::calibrated_db_spl> masker{};
    masker.source_index = 1;
    masker.level.value = 72.0;
    masker.level.calibration_profile_id = 42;
    masker.source_valid = true;
    masker.calibration_status = CalibrationEvidenceStatus::valid;

    assert(validate_single_masker_request(model, grid, masker) ==
           ContractStatus::valid);

    masker.calibration_status = CalibrationEvidenceStatus::stale;
    assert(validate_single_masker_request(model, grid, masker) ==
           ContractStatus::invalid_calibration);
    masker.calibration_status = CalibrationEvidenceStatus::valid;
    masker.level.calibration_profile_id = 0;
    assert(validate_single_masker_request(model, grid, masker) ==
           ContractStatus::invalid_calibration);
}

void domain_and_geometry_fail_closed() {
    ModelContract<LevelDomain::peaq_calibrated_energy,
                  LevelDomain::peaq_calibrated_energy> peaq{};
    peaq.family_id = 3;
    peaq.version = 1;
    peaq.mapping = BarkMapping::peaq_asinh_650;
    peaq.minimum_frequency_hz = 80.0;
    peaq.maximum_frequency_hz = 18000.0;
    peaq.minimum_level = 1e-12;
    peaq.maximum_level = 1e12;
    peaq.requires_calibration = true;
    peaq.expected_calibration_profile_id = 99;

    BarkGrid grid{};
    grid.mapping = BarkMapping::zwicker_psychic;
    grid.count = 1;
    grid.centres[0] = 1.0;
    grid.lower_edges[0] = 0.5;
    grid.upper_edges[0] = 1.5;
    grid.centre_frequencies_hz[0] = 1000.0;

    MaskerDescriptor<LevelDomain::peaq_calibrated_energy> masker{};
    masker.source_index = 0;
    masker.level.value = 1.0;
    masker.level.calibration_profile_id = 99;
    masker.source_valid = true;
    masker.calibration_status = CalibrationEvidenceStatus::valid;

    assert(validate_single_masker_request(peaq, grid, masker) ==
           ContractStatus::invalid_geometry);

    grid.mapping = BarkMapping::peaq_asinh_650;
    assert(validate_single_masker_request(peaq, grid, masker) ==
           ContractStatus::valid);

    grid.centre_frequencies_hz[0] = 20000.0;
    assert(validate_single_masker_request(peaq, grid, masker) ==
           ContractStatus::unsupported_frequency);

    grid.centre_frequencies_hz[0] = 1000.0;
    masker.level.value = 0.0;
    assert(validate_single_masker_request(peaq, grid, masker) ==
           ContractStatus::invalid_level);
    masker.level.value = 1.0;
    masker.source_valid = false;
    assert(validate_single_masker_request(peaq, grid, masker) ==
           ContractStatus::not_observable);
}

void bounded_storage_and_invalid_model() {
    static_assert(kMaxSpreadingBands == 128);
    static_assert(std::is_trivially_copyable_v<
        SpreadingResult<LevelDomain::peaq_calibrated_energy>>);
    SpreadingResult<LevelDomain::peaq_calibrated_energy> result{};
    assert(result.target_count == 0);
    for (double value : result.contributions) assert(value == 0.0);

    ModelContract<LevelDomain::normalized_digital_power,
                  LevelDomain::normalized_digital_power> model{};
    BarkGrid grid{};
    MaskerDescriptor<LevelDomain::normalized_digital_power> masker{};
    assert(validate_single_masker_request(model, grid, masker) ==
           ContractStatus::invalid_model);
}
} // namespace

int main() {
    valid_calibrated_request();
    domain_and_geometry_fail_closed();
    bounded_storage_and_invalid_model();
    return 0;
}
