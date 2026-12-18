#ifdef NDEBUG
#undef NDEBUG
#endif

#include <cassert>
#include <cmath>
#include <cstddef>
#include <limits>
#include <initializer_list>

// Test-only mathematical oracle for the two-slope level-dependent Bark
// approximation documented in PSYCHOACOUSTIC_LEVEL_DEPENDENT_SPREADING_RESEARCH.md.
// It intentionally has no dependency on production masking code and accepts
// hypothetical SPL values only. It is not an SPL estimator or calibrated model.

namespace {

double direct_spreading_db(double delta_bark, double masker_level_db_spl) {
    const double upward_side = delta_bark > 0.0 ? 1.0 : 0.0;
    const double level_excess = masker_level_db_spl > 40.0
        ? masker_level_db_spl - 40.0 : 0.0;
    const double slope = -27.0 + 0.37 * level_excess * upward_side;
    return slope * std::abs(delta_bark);
}

double direct_spreading_power_ratio(double delta_bark,
                                    double masker_level_db_spl) {
    return std::pow(10.0,
                    direct_spreading_db(delta_bark, masker_level_db_spl) / 10.0);
}

bool near(double a, double b, double tolerance = 1e-12) {
    return std::abs(a - b) <= tolerance;
}

void verify_reference_values() {
    // Explicit equation checkpoints; values are dB contributions, not
    // calibrated energy transfer weights.
    assert(near(direct_spreading_db(-1.0, 20.0), -27.0));
    assert(near(direct_spreading_db(-1.0, 40.0), -27.0));
    assert(near(direct_spreading_db(-1.0, 80.0), -27.0));
    assert(near(direct_spreading_db(1.0, 20.0), -27.0));
    assert(near(direct_spreading_db(1.0, 40.0), -27.0));
    assert(near(direct_spreading_db(1.0, 60.0), -19.6));
    assert(near(direct_spreading_db(1.0, 80.0), -12.2));
    assert(near(direct_spreading_db(1.0, 100.0), -4.8));

    // The peak/zero-separation convention is exactly 0 dB (unit ratio).
    for (double level : {20.0, 40.0, 60.0, 80.0, 100.0}) {
        assert(near(direct_spreading_db(0.0, level), 0.0));
        assert(near(direct_spreading_power_ratio(0.0, level), 1.0));
    }
}

void verify_level_dependence_is_directional() {
    constexpr double levels[] = {20.0, 40.0, 60.0, 80.0, 100.0};
    for (double delta : {-3.0, -1.0, -0.25}) {
        const double baseline = direct_spreading_db(delta, levels[0]);
        for (double level : levels) {
            assert(near(direct_spreading_db(delta, level), baseline));
        }
    }

    // On the positive Bark side, increasing hypothetical masker SPL makes
    // the slope shallower and the relative contribution larger.
    for (double delta : {0.25, 1.0, 2.0, 4.0}) {
        double previous_db = -std::numeric_limits<double>::infinity();
        double previous_ratio = 0.0;
        for (double level : levels) {
            const double value_db = direct_spreading_db(delta, level);
            const double ratio = direct_spreading_power_ratio(delta, level);
            assert(value_db >= previous_db);
            assert(ratio >= previous_ratio);
            assert(std::isfinite(value_db));
            assert(std::isfinite(ratio));
            assert(ratio > 0.0 && ratio <= 1.0);
            previous_db = value_db;
            previous_ratio = ratio;
        }
    }
}


double direct_finite_band_average(std::size_t target_band,
                                  std::size_t masker_band,
                                  double masker_level_db_spl,
                                  std::size_t subdivisions) {
    // Independent composite midpoint integration over both unit Bark bands.
    // This intentionally differs from the production Schroeder Gauss-Legendre
    // candidate and remains test-only.
    double sum = 0.0;
    for (std::size_t ti = 0; ti < subdivisions; ++ti) {
        const double target_bark = static_cast<double>(target_band) +
            (static_cast<double>(ti) + 0.5) / static_cast<double>(subdivisions);
        for (std::size_t si = 0; si < subdivisions; ++si) {
            const double masker_bark = static_cast<double>(masker_band) +
                (static_cast<double>(si) + 0.5) / static_cast<double>(subdivisions);
            sum += direct_spreading_power_ratio(
                target_bark - masker_bark, masker_level_db_spl);
        }
    }
    return sum / static_cast<double>(subdivisions * subdivisions);
}

void verify_finite_band_integration_properties() {
    constexpr double levels[] = {20.0, 40.0, 60.0, 80.0, 100.0};
    constexpr std::size_t n = 128;

    // A target band above its masker broadens with level; the reverse
    // direction stays on the fixed -27 dB/Bark side of this approximation.
    double previous_upward = 0.0;
    for (double level : levels) {
        const double upward = direct_finite_band_average(6, 5, level, n);
        const double downward = direct_finite_band_average(5, 6, level, n);
        assert(std::isfinite(upward) && upward > 0.0 && upward <= 1.0);
        assert(std::isfinite(downward) && downward > 0.0 && downward <= 1.0);
        assert(upward >= previous_upward);
        assert(near(downward,
                    direct_finite_band_average(5, 6, 20.0, n), 1e-14));
        previous_upward = upward;
    }

    // Same-band integration includes both sides of zero separation. It is
    // level-dependent even though the exact centre point is the unit peak.
    const double same_band_low = direct_finite_band_average(5, 5, 20.0, n);
    const double same_band_high = direct_finite_band_average(5, 5, 100.0, n);
    assert(same_band_high > same_band_low);
    assert(same_band_high < 1.0);

    // Regression checkpoints from a finer 256x256 midpoint reference.
    // The tolerance accounts for the deliberately coarser 128x128 oracle.
    assert(near(direct_finite_band_average(5, 5, 20.0, n),
                0.270075888599271, 3e-4));
    assert(near(direct_finite_band_average(6, 5, 80.0, n),
                0.111908677839839, 3e-5));
    assert(near(direct_finite_band_average(5, 6, 80.0, n),
                0.025768251821386, 3e-5));

    // Finite-band integration is not equivalent to evaluating only at band
    // centres: the centre samples are 1.0 for same-band and a single point
    // response for adjacent bands.
    assert(!near(same_band_low, direct_spreading_power_ratio(0.0, 20.0), 1e-3));
    assert(!near(direct_finite_band_average(6, 5, 80.0, n),
                 direct_spreading_power_ratio(1.0, 80.0), 1e-3));
}

void verify_distance_and_level_properties() {
    for (double level : {20.0, 40.0, 60.0, 80.0, 100.0}) {
        // Each side is linear in Bark distance in dB for a fixed level.
        assert(near(direct_spreading_db(2.0, level),
                    2.0 * direct_spreading_db(1.0, level)));
        assert(near(direct_spreading_db(-2.0, level),
                    2.0 * direct_spreading_db(-1.0, level)));
    }

    // The relative power ratio is the expected dB-to-power conversion.
    for (double delta : {-2.0, -0.5, 0.0, 0.5, 2.0}) {
        const double db = direct_spreading_db(delta, 80.0);
        const double ratio = direct_spreading_power_ratio(delta, 80.0);
        assert(near(ratio, std::pow(10.0, db / 10.0)));
    }
}

} // namespace

int main() {
    verify_reference_values();
    verify_level_dependence_is_directional();
    verify_distance_and_level_properties();
    verify_finite_band_integration_properties();
    return 0;
}
