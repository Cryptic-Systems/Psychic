// Deterministic research harness for bounded acoustic-feature adaptation.
// This is a synthetic evaluator, not a production audio model or callback component.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace {

enum class Decision {
    observing,
    invalid_input,
    sensor_change,
    unsupported,
    drift_detected,
    promoted,
    rejected
};

struct Observation {
    double feature = 0.0;
    std::uint32_t route_epoch = 0;
    bool valid = true;
};

class AdaptiveBaselineHarness {
public:
    static constexpr std::size_t kWindow = 8;

    explicit AdaptiveBaselineHarness(double initial = 0.0,
                                     std::uint32_t route_epoch = 1)
        : reference_(initial), accepted_(initial), route_epoch_(route_epoch) {}

    Decision observe(const Observation& observation,
                     const std::array<double, kWindow>& held_out) noexcept {
        if (!observation.valid || !std::isfinite(observation.feature))
            return Decision::invalid_input;
        if (observation.route_epoch != route_epoch_) {
            count_ = 0;
            return Decision::sensor_change;
        }
        if (std::fabs(observation.feature) > 1.0) {
            count_ = 0;
            return Decision::unsupported;
        }

        window_[next_] = observation.feature;
        next_ = (next_ + 1u) % kWindow;
        if (count_ < kWindow) ++count_;
        if (count_ != kWindow) return Decision::observing;

        double mean = 0.0;
        std::size_t persistent = 0;
        for (double value : window_) {
            const double residual = value - accepted_;
            mean += residual;
            if (std::fabs(residual) >= kResidualThreshold) ++persistent;
        }
        mean /= static_cast<double>(kWindow);
        if (persistent < 6u || std::fabs(mean) < kResidualThreshold)
            return Decision::observing;

        const double candidate = accepted_ +
            std::clamp(mean, -kMaximumUpdate, kMaximumUpdate);
        const double reference_error = mean_squared_error(reference_, held_out);
        const double candidate_error = mean_squared_error(candidate, held_out);

        if (!std::isfinite(reference_error) ||
            !std::isfinite(candidate_error)) {
            return Decision::rejected;
        }

        // The immutable reference is a recovery anchor. If it now validates
        // better than the accepted challenger, roll the challenger back.
        const double accepted_error = mean_squared_error(accepted_, held_out);
        if (reference_error + kValidationMargin < accepted_error) {
            accepted_ = reference_;
        }

        if (candidate_error + kValidationMargin >= reference_error)
            return Decision::rejected;

        accepted_ = candidate;
        return Decision::promoted;
    }

    double reference() const noexcept { return reference_; }
    double accepted() const noexcept { return accepted_; }

private:
    static constexpr double kResidualThreshold = 0.12;
    static constexpr double kMaximumUpdate = 0.25;
    static constexpr double kValidationMargin = 1.0e-12;

    static double mean_squared_error(
        double prediction,
        const std::array<double, kWindow>& outcomes) noexcept {
        double sum = 0.0;
        for (double outcome : outcomes) {
            if (!std::isfinite(outcome))
                return INFINITY;
            const double error = prediction - outcome;
            sum += error * error;
        }
        return sum / static_cast<double>(kWindow);
    }

    const double reference_;
    double accepted_;
    const std::uint32_t route_epoch_;
    std::array<double, kWindow> window_{};
    std::size_t count_ = 0;
    std::size_t next_ = 0;
};

std::array<double, AdaptiveBaselineHarness::kWindow> constant(double value) {
    std::array<double, AdaptiveBaselineHarness::kWindow> result{};
    result.fill(value);
    return result;
}

void stationary_baseline_does_not_drift() {
    AdaptiveBaselineHarness model;
    const auto held_out = constant(0.0);
    for (int i = 0; i < 64; ++i)
        assert(model.observe({0.0, 1u, true}, held_out) ==
               Decision::observing);
    assert(model.accepted() == 0.0);
}

void one_off_transient_does_not_update() {
    AdaptiveBaselineHarness model;
    const auto held_out = constant(0.0);
    assert(model.observe({0.8, 1u, true}, held_out) ==
           Decision::observing);
    for (int i = 0; i < 7; ++i)
        model.observe({0.0, 1u, true}, held_out);
    for (int i = 0; i < 16; ++i)
        model.observe({0.0, 1u, true}, held_out);
    assert(model.accepted() == 0.0);
}

void abrupt_change_is_bounded_and_validated() {
    AdaptiveBaselineHarness model;
    const auto held_out = constant(0.4);
    Decision result = Decision::observing;
    for (int i = 0; i < 8; ++i)
        result = model.observe({0.4, 1u, true}, held_out);
    assert(result == Decision::promoted);
    assert(std::fabs(model.accepted() - 0.25) < 1.0e-12);
    assert(model.reference() == 0.0);
}

void gradual_change_eventually_promotes() {
    AdaptiveBaselineHarness model;
    Decision result = Decision::observing;
    for (int i = 1; i <= 40 && result != Decision::promoted; ++i) {
        const double value = static_cast<double>(i) * 0.01;
        result = model.observe({value, 1u, true}, constant(value));
    }
    assert(result == Decision::promoted);
    assert(model.accepted() > 0.0);
    assert(model.accepted() <= 0.25);
}

void sensor_route_change_is_not_learned_as_environment() {
    AdaptiveBaselineHarness model;
    const auto held_out = constant(0.5);
    for (int i = 0; i < 8; ++i) {
        const Decision result = model.observe({0.5, 2u, true}, held_out);
        assert(result == Decision::sensor_change);
    }
    assert(model.accepted() == 0.0);
}

void unsupported_observation_abstains() {
    AdaptiveBaselineHarness model;
    const Decision result = model.observe({1.5, 1u, true}, constant(1.5));
    assert(result == Decision::unsupported);
    assert(model.accepted() == 0.0);
}

void held_out_regression_rejects_candidate() {
    AdaptiveBaselineHarness model;
    Decision result = Decision::observing;
    for (int i = 0; i < 8; ++i)
        result = model.observe({0.4, 1u, true}, constant(-0.4));
    assert(result == Decision::rejected);
    assert(model.accepted() == 0.0);
}

void invalid_observation_does_not_train() {
    AdaptiveBaselineHarness model;
    assert(model.observe({0.4, 1u, false}, constant(0.4)) ==
           Decision::invalid_input);
    assert(model.observe({INFINITY, 1u, true}, constant(0.4)) ==
           Decision::invalid_input);
    assert(model.accepted() == 0.0);
}

void accepted_model_recovers_when_condition_reverts() {
    AdaptiveBaselineHarness model;
    Decision result = Decision::observing;
    for (int i = 0; i < 8; ++i)
        result = model.observe({0.4, 1u, true}, constant(0.4));
    assert(result == Decision::promoted);
    assert(std::fabs(model.accepted() - 0.25) < 1.0e-12);

    result = Decision::observing;
    for (int i = 0; i < 8 && result != Decision::rejected; ++i)
        result = model.observe({0.0, 1u, true}, constant(0.0));
    // Capture the rollback decision itself; later observations correctly
    // return to the ordinary observing state once the reference is restored.
    assert(result == Decision::rejected);
    assert(std::fabs(model.accepted()) < 1.0e-12);
    assert(model.reference() == 0.0);
}

} // namespace

int main() {
    stationary_baseline_does_not_drift();
    one_off_transient_does_not_update();
    abrupt_change_is_bounded_and_validated();
    gradual_change_eventually_promotes();
    sensor_route_change_is_not_learned_as_environment();
    unsupported_observation_abstains();
    held_out_regression_rejects_candidate();
    invalid_observation_does_not_train();
    accepted_model_recovers_when_condition_reverts();
    return 0;
}
