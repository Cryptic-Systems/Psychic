#include "psychoacoustic_peaq_reference.h"
#include <cmath>
#include <cstddef>
#include <vector>
namespace psychic::psychoacoustic::research {
namespace {
constexpr double kP = 0.4;
bool valid_grid(const PeaqSpreadingGrid& g) noexcept {
    const auto n = g.bark_centres.size();
    if (n < 2 || g.centre_frequencies_hz.size() != n ||
        !std::isfinite(g.bark_step) || g.bark_step <= 0.0) return false;
    for (std::size_t i=0;i<n;++i) {
        if (!std::isfinite(g.bark_centres[i]) ||
            !std::isfinite(g.centre_frequencies_hz[i]) ||
            g.centre_frequencies_hz[i] <= 0.0) return false;
        if (i && (!(g.bark_centres[i] > g.bark_centres[i-1]) ||
            std::abs((g.bark_centres[i]-g.bark_centres[i-1])-g.bark_step)>1e-8)) return false;
    }
    return true;
}
double raw_power(const PeaqSpreadingGrid& g, std::size_t i,
                 std::size_t l, double e) noexcept {
    const double delta = g.bark_centres[i]-g.bark_centres[l];
    const double db = i <= l ? 27.0*delta :
        (-24.0-230.0/g.centre_frequencies_hz[l]+2.0*std::log10(e))*delta;
    return std::pow(10.0, db/10.0);
}
PeaqReferenceStatus build(const PeaqSpreadingGrid& g,
           const std::vector<PeaqCalibratedEnergyInput>& energies,
           std::vector<double>& matrix) {
    if (!valid_grid(g) || energies.size()!=g.bark_centres.size())
        return PeaqReferenceStatus::invalid_input;
    const std::size_t n=energies.size();
    std::vector<double> candidate(n*n,0.0);
    for (std::size_t l=0;l<n;++l) {
        const double e=energies[l].value;
        if (!std::isfinite(e) || e<=0.0) return PeaqReferenceStatus::invalid_input;
        double area=0.0;
        for (std::size_t i=0;i<n;++i) {
            const double v=raw_power(g,i,l,e);
            if (!std::isfinite(v) || v<0.0) return PeaqReferenceStatus::numerical_failure;
            area += v*g.bark_step;
        }
        if (!std::isfinite(area) || area<=0.0) return PeaqReferenceStatus::numerical_failure;
        for (std::size_t i=0;i<n;++i) {
            const double v=raw_power(g,i,l,e)/area;
            if (!std::isfinite(v) || v<0.0) return PeaqReferenceStatus::numerical_failure;
            candidate[i*n+l]=v;
        }
    }
    matrix.swap(candidate);
    return PeaqReferenceStatus::valid;
}
}
PeaqReferenceStatus peaq_spreading_matrix(const PeaqSpreadingGrid& g,
 const std::vector<PeaqCalibratedEnergyInput>& e,std::vector<double>& out) noexcept {
    out.clear();
    try { const auto status = build(g,e,out); if (status != PeaqReferenceStatus::valid) { out.clear(); return status; }
        return status;
    } catch (...) { out.clear(); return PeaqReferenceStatus::numerical_failure; }
}
PeaqReferenceStatus peaq_excitation_pattern(const PeaqSpreadingGrid& g,
 const std::vector<PeaqCalibratedEnergyInput>& e,PeaqExcitationPattern& out) noexcept {
    out.status=PeaqReferenceStatus::invalid_input; out.values.clear();
    try {
        std::vector<double> s;
        const auto input_status = build(g,e,s);
        if (input_status != PeaqReferenceStatus::valid) return input_status;
        const std::size_t n=e.size();
        std::vector<PeaqCalibratedEnergyInput> unit(n);
        for (auto& x:unit) x.value=1.0;
        std::vector<double> s0;
        if (build(g,unit,s0) != PeaqReferenceStatus::valid) return PeaqReferenceStatus::numerical_failure;
        std::vector<double> b(n,0.0), result(n,0.0);
        for (std::size_t i=0;i<n;++i) {
            double sum=0.0;
            for (std::size_t l=0;l<n;++l) sum += std::pow(s0[i*n+l],kP);
            b[i]=std::pow(sum,1.0/kP);
            if (!std::isfinite(b[i]) || b[i]<=0.0) return PeaqReferenceStatus::numerical_failure;
        }
        for (std::size_t i=0;i<n;++i) {
            double sum=0.0;
            for (std::size_t l=0;l<n;++l)
                sum += std::pow(e[l].value*s[i*n+l],kP);
            result[i]=std::pow(sum,1.0/kP)/b[i];
            if (!std::isfinite(result[i]) || result[i]<0.0) return PeaqReferenceStatus::numerical_failure;
        }
        out.values.swap(result); out.status=PeaqReferenceStatus::valid; return out.status;
    } catch (...) { out.values.clear(); out.status=PeaqReferenceStatus::numerical_failure; return out.status; }
}
} // namespace psychic::psychoacoustic::research
