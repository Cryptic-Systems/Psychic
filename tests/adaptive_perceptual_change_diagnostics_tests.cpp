// Deterministic change-diagnostics harness for adaptive perception research.
// Synthetic feature observations only; not linked to production DSP or callbacks.
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace {
constexpr std::size_t kFeatures = 3;
constexpr std::size_t kWindow = 8;
constexpr std::size_t kPersistentCount = 6;
constexpr double kChangeThreshold = 0.12;
constexpr double kNoveltyThreshold = 0.65;
constexpr double kHardSupportLimit = 1.0;
using Features = std::array<double, kFeatures>;

enum class State { collecting, stable, surprise, drift, novelty, sensor_fault, invalid, unsupported };
enum class Cause { none, isolated_deviation, persistent_supported_shift, persistent_out_of_reference,
                   explicit_sensor_health_failure, route_or_calibration_change,
                   invalid_observation, outside_hard_support };

struct SensorHealth {
    bool healthy = true;
    bool clipped = false;
    bool dropout = false;
    bool clock_discontinuity = false;
};
struct Observation {
    Features values{};
    std::uint32_t route_epoch = 1;
    std::uint32_t calibration_epoch = 1;
    SensorHealth sensor{};
    bool valid = true;
};
struct FeatureEvidence {
    double mean_residual = 0.0;
    double support_fraction = 0.0; // Evidence coverage, not a calibrated probability.
    std::size_t changed_count = 0;
    std::size_t directional_count = 0;
    bool persistent = false;
};
struct Trace {
    State state = State::collecting;
    Cause cause = Cause::none;
    std::array<FeatureEvidence, kFeatures> features{};
    bool abstain = false;
};

class ChangeDiagnostics {
public:
    explicit ChangeDiagnostics(Features reference = {}, std::uint32_t route = 1,
                               std::uint32_t calibration = 1) noexcept
        : reference_(reference), route_(route), calibration_(calibration) {}

    Trace observe(const Observation& observation) noexcept {
        Trace trace{};
        if (!observation.sensor.healthy || observation.sensor.clipped ||
            observation.sensor.dropout || observation.sensor.clock_discontinuity) {
            reset_window();
            trace.state = State::sensor_fault;
            trace.cause = Cause::explicit_sensor_health_failure;
            trace.abstain = true;
            return trace;
        }
        if (observation.route_epoch != route_ || observation.calibration_epoch != calibration_) {
            reset_window();
            trace.state = State::sensor_fault;
            trace.cause = Cause::route_or_calibration_change;
            trace.abstain = true;
            return trace;
        }
        if (!observation.valid) {
            reset_window();
            trace.state = State::invalid;
            trace.cause = Cause::invalid_observation;
            trace.abstain = true;
            return trace;
        }
        for (double value : observation.values) {
            if (!std::isfinite(value)) {
                reset_window();
                trace.state = State::invalid;
                trace.cause = Cause::invalid_observation;
                trace.abstain = true;
                return trace;
            }
            if (std::fabs(value) > kHardSupportLimit) {
                reset_window();
                trace.state = State::unsupported;
                trace.cause = Cause::outside_hard_support;
                trace.abstain = true;
                return trace;
            }
        }

        window_[next_] = observation.values;
        next_ = (next_ + 1u) % kWindow;
        if (count_ < kWindow) ++count_;
        if (count_ < kWindow) return trace;

        bool any_surprise = false;
        bool any_drift = false;
        bool any_novelty = false;
        for (std::size_t feature = 0; feature < kFeatures; ++feature) {
            double sum = 0.0;
            auto& evidence = trace.features[feature];
            for (const auto& sample : window_) {
                const double residual = sample[feature] - reference_[feature];
                sum += residual;
                if (std::fabs(residual) >= kChangeThreshold) {
                    ++evidence.changed_count;
                    if (residual > 0.0) ++evidence.directional_count;
                }
            }
            evidence.mean_residual = sum / static_cast<double>(kWindow);
            evidence.support_fraction =
                static_cast<double>(evidence.changed_count) / static_cast<double>(kWindow);
            const std::size_t opposite_count =
                evidence.changed_count - evidence.directional_count;
            const std::size_t dominant_direction =
                evidence.mean_residual >= 0.0 ? evidence.directional_count : opposite_count;
            // Persistence requires both repeated deviations and a consistent direction.
            evidence.persistent = evidence.changed_count >= kPersistentCount &&
                                  dominant_direction >= kPersistentCount;
            if (evidence.persistent &&
                std::fabs(evidence.mean_residual) >= kNoveltyThreshold) {
                any_novelty = true;
            } else if (evidence.persistent &&
                       std::fabs(evidence.mean_residual) >= kChangeThreshold) {
                any_drift = true;
            } else if (evidence.changed_count > 0) {
                any_surprise = true;
            }
        }

        if (any_novelty) {
            trace.state = State::novelty;
            trace.cause = Cause::persistent_out_of_reference;
            trace.abstain = true;
        } else if (any_drift) {
            trace.state = State::drift;
            trace.cause = Cause::persistent_supported_shift;
        } else if (any_surprise) {
            trace.state = State::surprise;
            trace.cause = Cause::isolated_deviation;
        } else {
            trace.state = State::stable;
        }
        return trace;
    }

private:
    void reset_window() noexcept { count_ = 0; next_ = 0; window_ = {}; }
    const Features reference_;
    const std::uint32_t route_;
    const std::uint32_t calibration_;
    std::array<Features, kWindow> window_{};
    std::size_t count_ = 0;
    std::size_t next_ = 0;
};

Observation sample(Features values) {
    Observation observation{};
    observation.values = values;
    return observation;
}
void stable_reference_is_not_a_change() {
    ChangeDiagnostics detector;
    Trace trace{};
    for (std::size_t i = 0; i < kWindow; ++i) trace = detector.observe(sample({0.0, 0.0, 0.0}));
    assert(trace.state == State::stable && trace.cause == Cause::none && !trace.abstain);
}
void isolated_outlier_is_surprise_not_drift() {
    ChangeDiagnostics detector;
    Trace trace = detector.observe(sample({0.5, 0.0, 0.0}));
    for (std::size_t i = 1; i < kWindow; ++i) trace = detector.observe(sample({0.0, 0.0, 0.0}));
    assert(trace.state == State::surprise && trace.cause == Cause::isolated_deviation);
    assert(trace.features[0].changed_count == 1 && !trace.features[0].persistent);
    assert(std::fabs(trace.features[0].support_fraction - 0.125) < 1e-12);
}
void sustained_supported_shift_is_drift() {
    ChangeDiagnostics detector;
    Trace trace{};
    for (std::size_t i = 0; i < kWindow; ++i) trace = detector.observe(sample({0.3, 0.0, 0.0}));
    assert(trace.state == State::drift && trace.cause == Cause::persistent_supported_shift);
    assert(trace.features[0].persistent && trace.features[0].directional_count == 8);
    assert(trace.features[0].support_fraction == 1.0 && !trace.abstain);
}
void sustained_out_of_reference_shift_is_novelty_and_abstains() {
    ChangeDiagnostics detector;
    Trace trace{};
    for (std::size_t i = 0; i < kWindow; ++i) trace = detector.observe(sample({0.8, 0.0, 0.0}));
    assert(trace.state == State::novelty && trace.cause == Cause::persistent_out_of_reference);
    assert(trace.abstain);
}
void alternating_deviations_are_not_mislabelled_as_persistent_drift() {
    ChangeDiagnostics detector;
    Trace trace{};
    for (std::size_t i = 0; i < kWindow; ++i)
        trace = detector.observe(sample({i % 2 == 0 ? 0.3 : -0.3, 0.0, 0.0}));
    assert(trace.state == State::surprise);
    assert(trace.features[0].changed_count == 8);
    assert(trace.features[0].directional_count == 4);
    assert(!trace.features[0].persistent);
}
void explicit_sensor_fault_takes_priority_and_resets_evidence() {
    ChangeDiagnostics detector;
    Trace trace{};
    for (std::size_t i = 0; i < 5; ++i) trace = detector.observe(sample({0.3, 0.0, 0.0}));
    auto faulty = sample({0.3, 0.0, 0.0});
    faulty.sensor.clipped = true;
    trace = detector.observe(faulty);
    assert(trace.state == State::sensor_fault && trace.cause == Cause::explicit_sensor_health_failure);
    assert(trace.abstain);
    for (std::size_t i = 0; i < 7; ++i) trace = detector.observe(sample({0.0, 0.0, 0.0}));
    assert(trace.state == State::collecting);
}
void route_and_calibration_changes_are_sensor_context_changes() {
    ChangeDiagnostics detector;
    auto changed = sample({0.3, 0.0, 0.0});
    changed.route_epoch = 2;
    Trace trace = detector.observe(changed);
    assert(trace.state == State::sensor_fault && trace.cause == Cause::route_or_calibration_change);
    changed = sample({0.3, 0.0, 0.0});
    changed.calibration_epoch = 2;
    trace = detector.observe(changed);
    assert(trace.state == State::sensor_fault && trace.abstain);
}
void invalid_and_unsupported_inputs_fail_closed() {
    ChangeDiagnostics detector;
    auto observation = sample({0.0, 0.0, 0.0});
    observation.valid = false;
    Trace trace = detector.observe(observation);
    assert(trace.state == State::invalid && trace.abstain);
    observation = sample({1.1, 0.0, 0.0});
    trace = detector.observe(observation);
    assert(trace.state == State::unsupported && trace.cause == Cause::outside_hard_support);
    assert(trace.abstain);
}
} // namespace
int main() {
    stable_reference_is_not_a_change();
    isolated_outlier_is_surprise_not_drift();
    sustained_supported_shift_is_drift();
    sustained_out_of_reference_shift_is_novelty_and_abstains();
    alternating_deviations_are_not_mislabelled_as_persistent_drift();
    explicit_sensor_fault_takes_priority_and_resets_evidence();
    route_and_calibration_changes_are_sensor_context_changes();
    invalid_and_unsupported_inputs_fail_closed();
    return 0;
}
