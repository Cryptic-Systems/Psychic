#pragma once
#include <vector>
namespace psychic::psychoacoustic::research {
enum class PeaqReferenceStatus { valid, invalid_input, unsupported_domain, numerical_failure };
struct PeaqCalibratedEnergyInput { double value = 0.0; };
struct PeaqSpreadingGrid {
    std::vector<double> bark_centres;
    std::vector<double> centre_frequencies_hz;
    double bark_step = 0.0;
};
struct PeaqExcitationPattern {
    PeaqReferenceStatus status = PeaqReferenceStatus::invalid_input;
    std::vector<double> values;
};
PeaqReferenceStatus peaq_spreading_matrix(const PeaqSpreadingGrid&, const std::vector<PeaqCalibratedEnergyInput>&, std::vector<double>&) noexcept;
PeaqReferenceStatus peaq_excitation_pattern(const PeaqSpreadingGrid&, const std::vector<PeaqCalibratedEnergyInput>&, PeaqExcitationPattern&) noexcept;
} // namespace psychic::psychoacoustic::research
