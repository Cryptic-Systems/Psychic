#include "psychoacoustic_peaq_reference.h"
#include <algorithm>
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
}
int main() { unit_area(); flat_unit_reference(); level_changes_upward_shape(); deterministic_and_fail_closed(); std::cout<<"PEAQ-style research reference tests passed\n"; }
