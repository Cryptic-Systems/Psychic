#include "psychoacoustic_peaq_bounded_adapter.h"
#include "psychoacoustic_peaq_reference.h"
#include <algorithm>
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include <cmath>
#include <iostream>
#include <type_traits>
#include <vector>

using namespace psychic::psychoacoustic::research;
namespace {
constexpr LevelDomain Domain = LevelDomain::peaq_calibrated_energy;
using Descriptor = MaskerDescriptor<Domain>;
using Model = ModelContract<Domain, Domain>;

BarkGrid make_grid() {
    BarkGrid grid;
    grid.mapping = BarkMapping::peaq_asinh_650;
    grid.count = 17;
    for (std::size_t i = 0; i < grid.count; ++i) {
        grid.centres[i] = 1.0 + 0.25 * static_cast<double>(i);
        grid.lower_edges[i] = grid.centres[i] - 0.125;
        grid.upper_edges[i] = grid.centres[i] + 0.125;
        grid.centre_frequencies_hz[i] =
            650.0 * std::sinh(grid.centres[i] / 7.0);
    }
    return grid;
}
Model make_model() {
    Model model;
    model.family_id = 0x50454151u;
    model.version = 1;
    model.mapping = BarkMapping::peaq_asinh_650;
    model.minimum_frequency_hz = 1.0;
    model.maximum_frequency_hz = 10000.0;
    model.minimum_level = 1e-250;
    model.maximum_level = 1e250;
    model.requires_calibration = true;
    model.expected_calibration_profile_id = 77;
    return model;
}
void prepare_maskers(const std::vector<PeaqCalibratedEnergyInput>& energy,
                     std::array<Descriptor, kMaxSpreadingBands>& maskers) {
    for (std::size_t i = 0; i < energy.size(); ++i) {
        maskers[i].source_index = i;
        maskers[i].level.value = energy[i].value;
        maskers[i].level.calibration_profile_id = 77;
        maskers[i].source_valid = true;
        maskers[i].calibration_status = CalibrationEvidenceStatus::valid;
    }
}
void compare_against_independent_reference() {
    const auto grid = make_grid();
    const auto model = make_model();
    const std::size_t n = grid.count;
    const double profiles[][3] = {
        {0.001, 0.1, 1.0}, {0.03, 0.7, 8.0}, {0.2, 2.0, 30.0}
    };
    for (const auto& profile : profiles) {
        std::vector<PeaqCalibratedEnergyInput> energy(n);
        for (std::size_t i = 0; i < n; ++i)
            energy[i].value = profile[i % 3] * (1.0 + 0.015 * i);
        std::array<Descriptor, kMaxSpreadingBands> maskers{};
        prepare_maskers(energy, maskers);
        PeaqBoundedOutput bounded;
        assert(compute_peaq_bounded(model, grid, maskers, bounded) ==
               ContractStatus::valid);
        assert(bounded.count == n);

        PeaqSpreadingGrid reference_grid;
        reference_grid.bark_step = 0.25;
        reference_grid.bark_centres.reserve(n);
        reference_grid.centre_frequencies_hz.reserve(n);
        for (std::size_t i = 0; i < n; ++i) {
            reference_grid.bark_centres.push_back(grid.centres[i]);
            reference_grid.centre_frequencies_hz.push_back(
                grid.centre_frequencies_hz[i]);
        }
        std::vector<double> reference_matrix;
        assert(peaq_spreading_matrix(reference_grid, energy, reference_matrix) ==
               PeaqReferenceStatus::valid);
        for (std::size_t i = 0; i < n * n; ++i)
            assert(std::abs(bounded.spreading[i] - reference_matrix[i]) <=
                   3e-12 * std::max(1.0, std::abs(reference_matrix[i])));

        PeaqExcitationPattern reference_excitation;
        assert(peaq_excitation_pattern(reference_grid, energy,
                                       reference_excitation) ==
               PeaqReferenceStatus::valid);
        for (std::size_t i = 0; i < n; ++i)
            assert(std::abs(bounded.excitation[i] -
                            reference_excitation.values[i]) <=
                   3e-11 * std::max(1.0,
                       std::abs(reference_excitation.values[i])));
    }
}
void validation_and_output_reset() {
    const auto grid = make_grid();
    const auto model = make_model();
    std::vector<PeaqCalibratedEnergyInput> energy(grid.count);
    for (auto& item : energy) item.value = 1.0;
    std::array<Descriptor, kMaxSpreadingBands> maskers{};
    prepare_maskers(energy, maskers);
    PeaqBoundedOutput output;
    assert(compute_peaq_bounded(model, grid, maskers, output) ==
           ContractStatus::valid);

    maskers[4].level.calibration_profile_id = 78;
    assert(compute_peaq_bounded(model, grid, maskers, output) ==
           ContractStatus::invalid_calibration);
    assert(output.count == 0);
    for (double value : output.spreading) assert(value == 0.0);
    for (double value : output.excitation) assert(value == 0.0);

    prepare_maskers(energy, maskers);
    maskers[3].source_valid = false;
    assert(compute_peaq_bounded(model, grid, maskers, output) ==
           ContractStatus::not_observable);
    assert(output.count == 0);

    prepare_maskers(energy, maskers);
    auto wrong_grid = grid;
    wrong_grid.mapping = BarkMapping::zwicker_psychic;
    assert(compute_peaq_bounded(model, wrong_grid, maskers, output) ==
           ContractStatus::invalid_geometry);
    assert(output.count == 0);

    auto irregular_grid = grid;
    irregular_grid.upper_edges[8] += 0.01;
    assert(compute_peaq_bounded(model, irregular_grid, maskers, output) ==
           ContractStatus::invalid_geometry);
}
static_assert(std::is_trivially_copyable_v<PeaqBoundedOutput>);
static_assert(std::is_trivially_copyable_v<Descriptor>);
}
int main() {
    compare_against_independent_reference();
    validation_and_output_reset();
    std::cout << "Bounded PEAQ adapter tests passed\n";
}
