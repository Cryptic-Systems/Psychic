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
    return 0;
}
