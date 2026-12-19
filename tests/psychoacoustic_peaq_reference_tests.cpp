#include "psychoacoustic_peaq_reference.h"
#include <algorithm>
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include <cmath>
#include <iostream>
#include <limits>
using namespace psychic::psychoacoustic::research;
namespace {
PeaqSpreadingGrid grid_fixture() {
    PeaqSpreadingGrid g; g.bark_step=0.25;
    for (int i=0;i<17;++i) {
        const double z=1.0+0.25*i;
        g.bark_centres.push_back(z);
        // Synthetic frequencies from the inverse PEAQ Bark mapping.
        g.centre_frequencies_hz.push_back(650.0*std::sinh(z/7.0));
    }
    return g;
}
void unit_area() {
    const auto g=grid_fixture(); std::vector<PeaqCalibratedEnergyInput> e(g.bark_centres.size());
    for (std::size_t i=0;i<e.size();++i) e[i].value=0.2+0.03*i;
    std::vector<double> s;
    assert(peaq_spreading_matrix(g,e,s)==PeaqReferenceStatus::valid);
    const std::size_t n=e.size(); assert(s.size()==n*n);
    for (std::size_t l=0;l<n;++l) {
        double area=0.0; for (std::size_t i=0;i<n;++i) area+=s[i*n+l]*g.bark_step;
        assert(std::abs(area-1.0)<1e-12);
    }
}
void flat_unit_reference() {
    const auto g=grid_fixture(); std::vector<PeaqCalibratedEnergyInput> e(g.bark_centres.size());
    for (auto& x:e) x.value=1.0;
    PeaqExcitationPattern out;
    assert(peaq_excitation_pattern(g,e,out)==PeaqReferenceStatus::valid);
    for (double x:out.values) assert(std::isfinite(x) && std::abs(x-1.0)<1e-12);
}
void level_changes_upward_shape() {
    const auto g=grid_fixture(); const std::size_t n=g.bark_centres.size();
    std::vector<PeaqCalibratedEnergyInput> lo(n),hi(n);
    for (auto& x:lo) x.value=1.0; for (auto& x:hi) x.value=1.0;
    lo[5].value=0.1; hi[5].value=10.0;
    std::vector<double> a,b;
    assert(peaq_spreading_matrix(g,lo,a)==PeaqReferenceStatus::valid);
    assert(peaq_spreading_matrix(g,hi,b)==PeaqReferenceStatus::valid);
    assert(std::abs(a[10*n+5]-b[10*n+5])>1e-8);
}
void deterministic_and_fail_closed() {
    const auto g=grid_fixture(); std::vector<PeaqCalibratedEnergyInput> e(g.bark_centres.size());
    for (std::size_t i=0;i<e.size();++i) e[i].value=0.1+0.02*i;
    PeaqExcitationPattern a,b;
    assert(peaq_excitation_pattern(g,e,a)==PeaqReferenceStatus::valid);
    assert(peaq_excitation_pattern(g,e,b)==PeaqReferenceStatus::valid);
    assert(a.values==b.values);
    e[3].value=std::numeric_limits<double>::quiet_NaN(); b.values={99.0};
    assert(peaq_excitation_pattern(g,e,b)==PeaqReferenceStatus::invalid_input);
    assert(b.values.empty());
}

double oracle_raw_power(const PeaqSpreadingGrid& g, std::size_t target,
                        std::size_t masker, double energy) {
    const double dz = g.bark_centres[target] - g.bark_centres[masker];
    const double slope_db_per_bark = target <= masker
        ? 27.0
        : -24.0 - 230.0 / g.centre_frequencies_hz[masker]
              + 2.0 * std::log10(energy);
    const double response_db = slope_db_per_bark * dz;
    return std::exp(response_db * std::log(10.0) / 10.0);
}

std::vector<double> independent_matrix_oracle(
    const PeaqSpreadingGrid& g,
    const std::vector<PeaqCalibratedEnergyInput>& energies) {
    const std::size_t n = energies.size();
    std::vector<double> result(n * n, 0.0);
    for (std::size_t source = 0; source < n; ++source) {
        double integral = 0.0;
        for (std::size_t target = 0; target < n; ++target)
            integral += oracle_raw_power(g, target, source,
                                         energies[source].value) * g.bark_step;
        for (std::size_t target = 0; target < n; ++target)
            result[target * n + source] =
                oracle_raw_power(g, target, source, energies[source].value) /
                integral;
    }
    return result;
}

std::vector<double> independent_excitation_oracle(
    const PeaqSpreadingGrid& g,
    const std::vector<PeaqCalibratedEnergyInput>& energies) {
    const std::size_t n = energies.size();
    const auto spreading = independent_matrix_oracle(g, energies);
    std::vector<PeaqCalibratedEnergyInput> unit(n);
    for (auto& item : unit) item.value = 1.0;
    const auto reference = independent_matrix_oracle(g, unit);
    std::vector<double> result(n, 0.0);
    constexpr double p = 0.4;
    for (std::size_t target = 0; target < n; ++target) {
        double numerator_sum = 0.0;
        double reference_sum = 0.0;
        for (std::size_t source = 0; source < n; ++source) {
            const double term = energies[source].value *
                                spreading[target * n + source];
            numerator_sum += std::pow(term, p);
            reference_sum += std::pow(reference[target * n + source], p);
        }
        result[target] = std::pow(numerator_sum / reference_sum, 1.0 / p);
    }
    return result;
}

void independent_oracle_cross_check() {
    const auto g = grid_fixture();
    const std::size_t n = g.bark_centres.size();
    const double profiles[][3] = {
        {0.001, 0.1, 1.0},
        {0.03, 0.7, 8.0},
        {0.2, 2.0, 30.0}
    };
    for (const auto& profile : profiles) {
        std::vector<PeaqCalibratedEnergyInput> energies(n);
        for (std::size_t i = 0; i < n; ++i)
            energies[i].value = profile[i % 3] * (1.0 + 0.015 * i);

        std::vector<double> actual_matrix;
        assert(peaq_spreading_matrix(g, energies, actual_matrix) ==
               PeaqReferenceStatus::valid);
        const auto expected_matrix = independent_matrix_oracle(g, energies);
        assert(actual_matrix.size() == expected_matrix.size());
        for (std::size_t i = 0; i < actual_matrix.size(); ++i)
            assert(std::abs(actual_matrix[i] - expected_matrix[i]) <=
                   2e-13 * std::max(1.0, std::abs(expected_matrix[i])));

        PeaqExcitationPattern actual;
        assert(peaq_excitation_pattern(g, energies, actual) ==
               PeaqReferenceStatus::valid);
        const auto expected_excitation =
            independent_excitation_oracle(g, energies);
        for (std::size_t i = 0; i < n; ++i)
            assert(std::abs(actual.values[i] - expected_excitation[i]) <=
                   2e-12 * std::max(1.0, std::abs(expected_excitation[i])));
    }
}

void numerical_edges_and_grid_rejection() {
    auto g = grid_fixture();
    const std::size_t n = g.bark_centres.size();
    std::vector<PeaqCalibratedEnergyInput> energies(n);
    for (auto& item : energies) item.value = 1.0;

    energies[4].value = 1e-250;
    std::vector<double> matrix;
    assert(peaq_spreading_matrix(g, energies, matrix) ==
           PeaqReferenceStatus::valid);
    for (double value : matrix) assert(std::isfinite(value) && value >= 0.0);

    // A very large but finite energy is still representable on this
    // quarter-Bark fixture; do not mistake "large" for overflow.
    energies[4].value = 1e250;
    assert(peaq_spreading_matrix(g, energies, matrix) ==
           PeaqReferenceStatus::valid);
    for (double value : matrix) assert(std::isfinite(value) && value >= 0.0);

    // Exercise the numerical-failure path with valid, deliberately extreme
    // grid geometry that makes the level-dependent exponent overflow.
    auto extreme_grid = grid_fixture();
    extreme_grid.bark_step = 100.0;
    for (std::size_t i = 0; i < n; ++i) {
        extreme_grid.bark_centres[i] = 100.0 * static_cast<double>(i);
        extreme_grid.centre_frequencies_hz[i] = 1000.0;
        energies[i].value = 1e250;
    }
    matrix.assign(1, 123.0);
    assert(peaq_spreading_matrix(extreme_grid, energies, matrix) ==
           PeaqReferenceStatus::numerical_failure);
    assert(matrix.empty());

    energies.assign(n, PeaqCalibratedEnergyInput{1.0});
    g.bark_centres[7] += 0.01;
    assert(peaq_spreading_matrix(g, energies, matrix) ==
           PeaqReferenceStatus::invalid_input);
    assert(matrix.empty());
}

}
int main() { unit_area(); flat_unit_reference(); level_changes_upward_shape(); deterministic_and_fail_closed(); independent_oracle_cross_check(); numerical_edges_and_grid_rejection(); std::cout<<"PEAQ-style research reference tests passed\n"; }
