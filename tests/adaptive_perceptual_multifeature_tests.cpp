// Deterministic multi-feature adaptive evaluator.
// Synthetic research harness only; not linked to production DSP or audio callbacks.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace {
constexpr std::size_t kFeatures = 3;
constexpr std::size_t kWindow = 8;
using Features = std::array<double, kFeatures>;
enum class SplitRole { adaptation, validation, final_test };

class EvaluationManifest {
public:
    EvaluationManifest() = default;
    static EvaluationManifest create(std::uint64_t split_id, std::uint64_t dataset_version,
                                     SplitRole role,
                                     std::array<std::uint64_t, kWindow> sample_ids) noexcept {
        return EvaluationManifest(split_id, dataset_version, role, sample_ids);
    }
    bool valid_validation() const noexcept {
        if (split_id_ == 0 || dataset_version_ == 0 || role_ != SplitRole::validation) return false;
        for (std::size_t i = 0; i < kWindow; ++i) {
            if (sample_ids_[i] == 0) return false;
            for (std::size_t j = i + 1u; j < kWindow; ++j)
                if (sample_ids_[i] == sample_ids_[j]) return false;
        }
        return true;
    }
    const std::array<std::uint64_t, kWindow>& sample_ids() const noexcept { return sample_ids_; }
    std::uint64_t split_id() const noexcept { return split_id_; }
    std::uint64_t dataset_version() const noexcept { return dataset_version_; }
private:
    EvaluationManifest(std::uint64_t split_id, std::uint64_t dataset_version, SplitRole role,
                       std::array<std::uint64_t, kWindow> sample_ids) noexcept
        : split_id_(split_id), dataset_version_(dataset_version), role_(role), sample_ids_(sample_ids) {}
    std::uint64_t split_id_ = 0;
    std::uint64_t dataset_version_ = 0;
    SplitRole role_ = SplitRole::adaptation;
    std::array<std::uint64_t, kWindow> sample_ids_{};
};

// Caller-owned reuse ledger. A production owner must persist this record
// atomically with model/split identity; sharing it across evaluator instances
// prevents a restart from silently resetting the validation decision budget.
struct ValidationReuseLedger {
    struct Record {
        bool occupied = false;
        std::uint64_t split_id = 0;
        std::uint64_t dataset_version = 0;
        std::array<std::uint64_t, kWindow> sample_ids{};
        std::array<Features, kWindow> outcomes{};
    };
    // A bounded ledger can bind more than one independently identified
    // validation split without allowing a caller to mutate an existing split.
    std::array<Record, 2> records{};
    std::size_t decisions = 0;

    bool consume(const EvaluationManifest& manifest,
                 const std::array<Features, kWindow>& validation_outcomes,
                 std::size_t maximum) noexcept {
        if (!manifest.valid_validation() || decisions >= maximum) return false;
        Record* available = nullptr;
        for (auto& record : records) {
            if (!record.occupied) {
                if (available == nullptr) available = &record;
                continue;
            }
            if (record.split_id != manifest.split_id()) {
                // Distinct split labels must also refer to disjoint samples;
                // relabeling the same population cannot mint another budget.
                for (const auto prior_id : record.sample_ids)
                    for (const auto current_id : manifest.sample_ids())
                        if (prior_id == current_id) return false;
                continue;
            }
            // A split ID is globally unique within this ledger. Reusing it
            // with another dataset version, sample population, or target set
            // is mutation, not a distinct validation split.
            if (record.dataset_version != manifest.dataset_version() ||
                record.sample_ids != manifest.sample_ids() ||
                record.outcomes != validation_outcomes) return false;
            ++decisions;
            return true;
        }
        if (available == nullptr) return false;
        available->occupied = true;
        available->split_id = manifest.split_id();
        available->dataset_version = manifest.dataset_version();
        available->sample_ids = manifest.sample_ids();
        available->outcomes = validation_outcomes;
        ++decisions;
        return true;
    }
};

struct HeldOut {
    std::array<Features, kWindow> values{};
    EvaluationManifest manifest{};
};

enum class State { observing, drift, promoted, rejected, rolled_back, invalid, sensor_change, unsupported };
enum class Cause { none, persistent_feature_shift, held_out_regression, reference_recovery,
                   evaluation_provenance, low_input_quality, route_or_calibration_change, out_of_support,
                   model_disagreement };

struct Observation {
    Features values{};
    std::uint64_t sample_id = 0;
    std::uint32_t route_epoch = 1;
    std::uint32_t calibration_epoch = 1;
    double input_quality = 1.0;
    bool valid = true;
};

enum class EvidenceQuality { insufficient_support, partial_support, contradictory, consistent_support };

struct FeatureTrace {
    double residual_mean = 0.0;
    double support_fraction = 0.0; // Fraction of observations beyond the residual threshold; not probability.
    std::size_t changed_count = 0;
    std::size_t positive_count = 0;
    EvidenceQuality evidence_quality = EvidenceQuality::insufficient_support;
    bool drift = false;
    bool disagreement = false;
};

struct Trace {
    State state = State::observing;
    Cause cause = Cause::none;
    std::array<FeatureTrace, kFeatures> features{};
    bool abstain = false;
    bool model_disagreement = false; // Diagnostic orthogonal to the primary transition cause.
};

class MultiFeatureEvaluator {
public:
    explicit MultiFeatureEvaluator(Features reference = {},
                                   std::uint32_t route = 1,
                                   std::uint32_t calibration = 1,
                                   ValidationReuseLedger* reuse_ledger = nullptr)
        : reference_(reference), accepted_(reference), route_(route), calibration_(calibration),
          reuse_ledger_(reuse_ledger != nullptr ? reuse_ledger : &owned_reuse_ledger_) {}

    Trace observe(const Observation& observation, const HeldOut& held_out) noexcept {
        Trace trace{};
        if (!observation.valid || !std::isfinite(observation.input_quality) ||
            observation.input_quality < 0.0 || observation.input_quality > 1.0) {
            trace.state = State::invalid; trace.cause = Cause::low_input_quality;
            trace.abstain = true; count_ = 0; next_ = 0; return trace;
        }
        if (observation.input_quality < kMinimumQuality) {
            trace.state = State::invalid; trace.cause = Cause::low_input_quality;
            trace.abstain = true; count_ = 0; next_ = 0; return trace;
        }
        if (observation.route_epoch != route_ ||
            observation.calibration_epoch != calibration_) {
            trace.state = State::sensor_change;
            trace.cause = Cause::route_or_calibration_change;
            trace.abstain = true; count_ = 0; next_ = 0; return trace;
        }
        for (double value : observation.values) {
            if (!std::isfinite(value) || std::fabs(value) > kSupportLimit) {
                trace.state = State::unsupported; trace.cause = Cause::out_of_support;
                trace.abstain = true; count_ = 0; next_ = 0; return trace;
            }
        }

        // Validation evidence must have unique, explicit provenance and must
        // be disjoint from every adaptation observation in the active window.
        bool invalid_provenance = observation.sample_id == 0 ||
                                  !held_out.manifest.valid_validation();
        for (std::size_t i = 0; i < kWindow; ++i) {
            if (held_out.manifest.sample_ids()[i] == 0) invalid_provenance = true;
            for (std::size_t j = i + 1u; j < kWindow; ++j)
                if (held_out.manifest.sample_ids()[i] == held_out.manifest.sample_ids()[j])
                    invalid_provenance = true;
            if (held_out.manifest.sample_ids()[i] == observation.sample_id)
                invalid_provenance = true;
            if (i < count_ && window_sample_ids_[i] == observation.sample_id)
                invalid_provenance = true;
        }
        for (std::size_t i = 0; i < count_; ++i)
            for (std::size_t j = 0; j < kWindow; ++j)
                if (window_sample_ids_[i] == held_out.manifest.sample_ids()[j])
                    invalid_provenance = true;
        if (invalid_provenance) {
            trace.state = State::invalid; trace.cause = Cause::evaluation_provenance;
            trace.abstain = true; count_ = 0; next_ = 0; return trace;
        }

        window_[next_] = observation.values;
        window_sample_ids_[next_] = observation.sample_id;
        next_ = (next_ + 1u) % kWindow;
        if (count_ < kWindow) ++count_;
        if (count_ != kWindow) return trace;
        // Evaluate only non-overlapping evidence batches. Re-scoring a sliding
        // window on every observation would repeatedly query the same holdout.
        if (next_ != 0u) return trace;
        bool any_drift = false;
        bool any_rollback = false;
        bool any_rejection = false;

        // First establish whether the completed observation batch contains
        // directional drift evidence. Stationary batches do not consume
        // scarce held-out validation decisions.
        for (std::size_t f = 0; f < kFeatures; ++f) {
            double residual_sum = 0.0;
            auto& evidence = trace.features[f];
            for (const auto& sample : window_) {
                const double residual = sample[f] - accepted_[f];
                residual_sum += residual;
                if (std::fabs(residual) >= kResidualThreshold) {
                    ++evidence.changed_count;
                    if (residual > 0.0) ++evidence.positive_count;
                }
            }
            const double mean = residual_sum / static_cast<double>(kWindow);
            evidence.residual_mean = mean;
            evidence.support_fraction =
                static_cast<double>(evidence.changed_count) / static_cast<double>(kWindow);
            const std::size_t negative_count = evidence.changed_count - evidence.positive_count;
            const std::size_t dominant_direction =
                mean >= 0.0 ? evidence.positive_count : negative_count;
            if (evidence.changed_count == 0) {
                evidence.evidence_quality = EvidenceQuality::insufficient_support;
            } else if (evidence.changed_count >= kPersistenceCount &&
                       dominant_direction >= kPersistenceCount) {
                evidence.evidence_quality = EvidenceQuality::consistent_support;
            } else if (evidence.changed_count >= kPersistenceCount) {
                evidence.evidence_quality = EvidenceQuality::contradictory;
            } else {
                evidence.evidence_quality = EvidenceQuality::partial_support;
            }
            evidence.disagreement =
                std::fabs(accepted_[f] - reference_[f]) >= kResidualThreshold;
            evidence.drift =
                evidence.evidence_quality == EvidenceQuality::consistent_support &&
                std::fabs(mean) >= kResidualThreshold;
            any_drift = any_drift || evidence.drift;
            trace.model_disagreement = trace.model_disagreement || evidence.disagreement;
        }

        if (!any_drift) return trace;

        // Spend held-out evidence only when this batch could change model state.
        // Stationary monitoring must not exhaust the independent-evaluation budget.
        if (validation_evaluations_ >= kMaximumValidationEvaluations ||
            reuse_ledger_ == nullptr ||
            !reuse_ledger_->consume(held_out.manifest, held_out.values,
                                    kMaximumValidationEvaluations)) {
            trace.state = State::invalid; trace.cause = Cause::evaluation_provenance;
            trace.abstain = true; count_ = 0; next_ = 0; return trace;
        }
        ++validation_evaluations_;

        // Only a batch that could trigger promotion or rollback may spend a
        // held-out decision. This keeps stationary monitoring from exhausting
        // the independent-evaluation budget.
        if (validation_evaluations_ >= kMaximumValidationEvaluations ||
            reuse_ledger_ == nullptr ||
            !reuse_ledger_->consume(held_out.manifest, held_out.values,
                                    kMaximumValidationEvaluations)) {
            trace.state = State::invalid; trace.cause = Cause::evaluation_provenance;
            trace.abstain = true; count_ = 0; next_ = 0; return trace;
        }
        ++validation_evaluations_;

        for (std::size_t f = 0; f < kFeatures; ++f) {
            const auto& evidence = trace.features[f];
            if (!evidence.drift) continue;

            const double reference_error = mse(reference_[f], held_out, f);
            const double accepted_error = mse(accepted_[f], held_out, f);
            if (!std::isfinite(reference_error) || !std::isfinite(accepted_error)) {
                trace.state = State::rejected; trace.cause = Cause::held_out_regression;
                trace.abstain = true; return trace;
            }
            // Rollback requires a larger evidence margin than mere numerical
            // superiority. The neutral band prevents small score fluctuations
            // around a tie from repeatedly switching the accepted model.
            if (reference_error + kRollbackImprovementMargin < accepted_error ||
                has_group_regression(accepted_[f], reference_[f], held_out, f,
                                     kRollbackImprovementMargin)) {
                accepted_[f] = reference_[f];
                any_rollback = true;
                continue;
            }

            const double candidate = accepted_[f] +
                std::clamp(evidence.residual_mean, -kMaximumUpdate, kMaximumUpdate);
            const double candidate_error = mse(candidate, held_out, f);
            // Promotion and rollback have distinct margins. These fixture
            // values exercise hysteresis mechanics; they are not perceptual
            // thresholds and require external calibration before deployment.
            if (!std::isfinite(candidate_error) ||
                candidate_error + kPromotionImprovementMargin >= reference_error ||
                has_group_regression(candidate, reference_[f], held_out, f,
                                     kValidationMargin)) {
                any_rejection = true;
                continue;
            }
            accepted_[f] = candidate;
        }

        if (any_rollback) {
            trace.state = State::rolled_back; trace.cause = Cause::reference_recovery;
        } else if (any_rejection) {
            trace.state = State::rejected; trace.cause = Cause::held_out_regression;
            trace.abstain = true;
        } else if (any_drift) {
            trace.state = State::promoted; trace.cause = Cause::persistent_feature_shift;
        }
        for (const auto& feature : trace.features)
            trace.model_disagreement = trace.model_disagreement || feature.disagreement;
        return trace;
    }

    const Features& reference() const noexcept { return reference_; }
    const Features& accepted() const noexcept { return accepted_; }

private:
    static constexpr double kMinimumQuality = 0.8;
    static constexpr double kSupportLimit = 1.0;
    static constexpr double kResidualThreshold = 0.12;
    static constexpr double kMaximumUpdate = 0.25;
    static constexpr double kValidationMargin = 1.0e-12;
    static constexpr double kPromotionImprovementMargin = 0.01;
    static constexpr double kRollbackImprovementMargin = 0.02;
    static constexpr std::size_t kPersistenceCount = 6;
    // A model instance gets only two validation decisions before requiring
    // a fresh, externally managed evaluation lifecycle.
    static constexpr std::size_t kMaximumValidationEvaluations = 2;

    static double mse(double prediction, const HeldOut& outcomes,
                      std::size_t feature) noexcept {
        double sum = 0.0;
        for (const auto& outcome : outcomes.values) {
            if (!std::isfinite(outcome[feature])) return INFINITY;
            const double error = prediction - outcome[feature];
            sum += error * error;
        }
        return sum / static_cast<double>(kWindow);
    }

    // Two predeclared strata prevent a pooled average from hiding harm in
    // one held-out condition. This synthetic harness uses equal-sized halves.
    static bool has_group_regression(double candidate, double reference,
                                     const HeldOut& outcomes, std::size_t feature,
                                     double minimum_regression_margin) noexcept {
        constexpr std::size_t group_size = kWindow / 2u;
        for (std::size_t group = 0; group < 2u; ++group) {
            double candidate_sum = 0.0;
            double reference_sum = 0.0;
            for (std::size_t i = group * group_size;
                 i < (group + 1u) * group_size; ++i) {
                const double target = outcomes.values[i][feature];
                if (!std::isfinite(target)) return true;
                const double candidate_error = candidate - target;
                const double reference_error = reference - target;
                candidate_sum += candidate_error * candidate_error;
                reference_sum += reference_error * reference_error;
            }
            candidate_sum /= static_cast<double>(group_size);
            reference_sum /= static_cast<double>(group_size);
            if (candidate_sum > reference_sum + minimum_regression_margin)
                return true;
        }
        return false;
    }

    const Features reference_;
    Features accepted_;
    const std::uint32_t route_;
    const std::uint32_t calibration_;
    ValidationReuseLedger owned_reuse_ledger_{};
    ValidationReuseLedger* reuse_ledger_ = nullptr;
    std::array<Features, kWindow> window_{};
    std::array<std::uint64_t, kWindow> window_sample_ids_{};
    std::size_t count_ = 0;
    std::size_t next_ = 0;
    std::size_t validation_evaluations_ = 0;
};

HeldOut constant(Features value) {
    HeldOut result{};
    result.values.fill(value);
    std::array<std::uint64_t, kWindow> ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        ids[i] = 1000u + static_cast<std::uint64_t>(i);
    result.manifest = EvaluationManifest::create(1u, 1u, SplitRole::validation, ids);
    return result;
}

Observation sample(Features values, std::uint64_t sample_id = 0) {
    static std::uint64_t next_sample_id = 1;
    Observation result{};
    result.values = values;
    result.sample_id = sample_id == 0 ? next_sample_id++ : sample_id;
    return result;
}

void feature_attribution_updates_only_changed_dimension() {
    MultiFeatureEvaluator model;
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), constant({0.4, 0.0, 0.0}));
    assert(result.state == State::promoted);
    assert(result.features[0].drift);
    assert(!result.features[1].drift && !result.features[2].drift);
    assert(std::fabs(model.accepted()[0] - 0.25) < 1e-12);
    assert(model.accepted()[1] == 0.0 && model.accepted()[2] == 0.0);
    assert(model.reference()[0] == 0.0);
}

void transient_does_not_trigger_persistent_drift() {
    MultiFeatureEvaluator model;
    model.observe(sample({0.8, 0.0, 0.0}), constant({0.0, 0.0, 0.0}));
    Trace result{};
    for (int i = 0; i < 7; ++i)
        result = model.observe(sample({0.0, 0.0, 0.0}), constant({0.0, 0.0, 0.0}));
    assert(result.state == State::observing);
    assert(model.accepted() == Features{});
}

void low_quality_invalid_and_out_of_support_abstain() {
    MultiFeatureEvaluator model;
    auto observation = sample({0.3, 0.0, 0.0});
    observation.input_quality = 0.2;
    Trace result = model.observe(observation, constant({0.3, 0.0, 0.0}));
    assert(result.abstain && result.cause == Cause::low_input_quality);
    observation = sample({1.2, 0.0, 0.0});
    result = model.observe(observation, constant({1.2, 0.0, 0.0}));
    assert(result.abstain && result.cause == Cause::out_of_support);
    observation = sample({0.3, 0.0, 0.0});
    observation.valid = false;
    result = model.observe(observation, constant({0.3, 0.0, 0.0}));
    assert(result.state == State::invalid && model.accepted() == Features{});
}

void route_and_calibration_changes_are_not_learned() {
    MultiFeatureEvaluator model;
    auto observation = sample({0.5, 0.0, 0.0});
    observation.route_epoch = 2;
    Trace result = model.observe(observation, constant({0.5, 0.0, 0.0}));
    assert(result.state == State::sensor_change);
    observation.route_epoch = 1;
    observation.calibration_epoch = 2;
    result = model.observe(observation, constant({0.5, 0.0, 0.0}));
    assert(result.state == State::sensor_change);
    assert(model.accepted() == Features{});
}

void held_out_regression_rejects_without_promotion() {
    MultiFeatureEvaluator model;
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), constant({-0.4, 0.0, 0.0}));
    assert(result.state == State::rejected && result.abstain);
    assert(model.accepted() == Features{});
}

void pooled_improvement_cannot_hide_condition_regression() {
    MultiFeatureEvaluator model;
    HeldOut mixed = constant({0.0, 0.0, 0.0});
    for (std::size_t i = 0; i < mixed.values.size(); ++i)
        mixed.values[i] = (i < 4u) ? Features{1.0, 0.0, 0.0}
                                   : Features{-0.1, 0.0, 0.0};
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), mixed);

    // The candidate improves pooled MSE but harms the second held-out stratum.
    const double reference_pooled = 0.5 * (1.0 * 1.0 + 0.1 * 0.1);
    const double candidate_pooled = 0.5 * (0.75 * 0.75 + 0.35 * 0.35);
    assert(candidate_pooled < reference_pooled);
    assert(result.state == State::rejected && result.abstain);
    assert(model.accepted() == Features{});
}

void reference_wins_and_rolls_back_feature_challenger() {
    ValidationReuseLedger ledger{};
    MultiFeatureEvaluator model({}, 1u, 1u, &ledger);
    Trace result{};
    for (int i = 0; i < 8; ++i) {
        result = model.observe(sample({0.4, 0.0, 0.0}), constant({0.4, 0.0, 0.0}));
        if (i < 7) assert(ledger.decisions == 0u);
        else assert(ledger.decisions == 1u);
    }
    assert(result.state == State::promoted);
    assert(model.accepted()[0] > 0.0);
    auto baseline_outcomes = constant({0.0, 0.0, 0.0});
    std::array<std::uint64_t, kWindow> baseline_ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        baseline_ids[i] = 7000u + static_cast<std::uint64_t>(i);
    baseline_outcomes.manifest =
        EvaluationManifest::create(2u, 1u, SplitRole::validation, baseline_ids);
    for (int i = 0; i < 8 && result.state != State::rolled_back; ++i)
        result = model.observe(sample({0.0, 0.0, 0.0}), baseline_outcomes);
    assert(result.features[0].drift);
    assert(ledger.decisions == 2u);
    assert(result.cause == Cause::reference_recovery);
    assert(result.state == State::rolled_back);
    assert(model.accepted() == Features{});
}

void hysteresis_neutral_band_prevents_small_score_reversal() {
    MultiFeatureEvaluator model;
    Trace result{};
    const auto shifted = constant({0.4, 0.0, 0.0});
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), shifted);
    assert(result.state == State::promoted);
    const double promoted_value = model.accepted()[0];
    assert(promoted_value > 0.0);

    // The reference is slightly better on this independent split, but by
    // less than the rollback margin. The challenger must not be switched out.
    // A persistent observation shift triggers evaluation, but the proposed
    // candidate is worse than the reference and cannot clear promotion margin.
    auto near_tie = constant({0.12, 0.0, 0.0});
    std::array<std::uint64_t, kWindow> ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        ids[i] = 8000u + static_cast<std::uint64_t>(i);
    near_tie.manifest = EvaluationManifest::create(2u, 1u, SplitRole::validation, ids);
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({promoted_value + 0.15, 0.0, 0.0}), near_tie);
    assert(result.state == State::rejected && result.abstain);
    assert(model.accepted()[0] == promoted_value);
}

void trace_exposes_evidence_quality_and_model_disagreement() {
    MultiFeatureEvaluator model;
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), constant({0.4, 0.0, 0.0}));
    assert(result.features[0].drift);
    assert(result.features[0].residual_mean >= 0.12);
    assert(result.features[0].evidence_quality == EvidenceQuality::consistent_support);
    assert(result.features[0].changed_count == 8);
    assert(result.features[0].support_fraction == 1.0);
    // Disagreement is measured against the reference on the next evaluation
    // window, after the first candidate has been promoted.
    // Inspect the first complete evaluation after promotion. Later windows
    // are expected to settle to observing once the challenger matches outcomes.
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), constant({0.4, 0.0, 0.0}));
    assert(result.features[0].disagreement);
    assert(result.model_disagreement);
    // Disagreement is diagnostic metadata; it must not erase the reason
    // the evaluator promoted this window.
    assert(result.state == State::promoted);
    assert(result.cause == Cause::persistent_feature_shift);
}

void held_out_provenance_must_be_disjoint_and_unique() {
    MultiFeatureEvaluator overlap_model;
    const auto held_out = constant({0.4, 0.0, 0.0});
    // Explicitly reuse a held-out sample identity as adaptation evidence.
    Trace result = overlap_model.observe(sample({0.4, 0.0, 0.0}, 1000u), held_out);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(overlap_model.accepted() == Features{});

    MultiFeatureEvaluator duplicate_validation_model;
    HeldOut duplicated = constant({0.4, 0.0, 0.0});
    std::array<std::uint64_t, kWindow> duplicate_ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        duplicate_ids[i] = 1000u + static_cast<std::uint64_t>(i);
    duplicate_ids[1] = duplicate_ids[0];
    duplicated.manifest = EvaluationManifest::create(2u, 1u, SplitRole::validation, duplicate_ids);
    result = duplicate_validation_model.observe(sample({0.4, 0.0, 0.0}), duplicated);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(duplicate_validation_model.accepted() == Features{});

    MultiFeatureEvaluator duplicate_training_model;
    const auto clean_validation = constant({0.4, 0.0, 0.0});
    duplicate_training_model.observe(sample({0.4, 0.0, 0.0}, 77u), clean_validation);
    result = duplicate_training_model.observe(sample({0.4, 0.0, 0.0}, 77u), clean_validation);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(duplicate_training_model.accepted() == Features{});
}

void evaluation_manifest_rejects_wrong_role_and_missing_identity() {
    const auto values = Features{0.4, 0.0, 0.0};
    std::array<std::uint64_t, kWindow> ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        ids[i] = 2000u + static_cast<std::uint64_t>(i);

    HeldOut final_test{};
    final_test.values.fill(values);
    final_test.manifest = EvaluationManifest::create(9u, 3u, SplitRole::final_test, ids);
    MultiFeatureEvaluator final_model;
    Trace result = final_model.observe(sample(values), final_test);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance && result.abstain);
    assert(final_model.accepted() == Features{});

    HeldOut missing_identity{};
    missing_identity.values.fill(values);
    missing_identity.manifest = EvaluationManifest::create(0u, 3u, SplitRole::validation, ids);
    MultiFeatureEvaluator missing_model;
    result = missing_model.observe(sample(values), missing_identity);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance && result.abstain);
    assert(missing_model.accepted() == Features{});
}

void oscillating_environment_rolls_back_then_fails_closed() {
    ValidationReuseLedger ledger{};
    const auto held_out = constant({0.4, 0.0, 0.0});
    MultiFeatureEvaluator model({}, 1u, 1u, &ledger);
    Trace result{};

    // First stable shift: candidate earns one bounded promotion.
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), held_out);
    assert(result.state == State::promoted);
    assert(model.accepted()[0] > 0.0);
    assert(model.reference()[0] == 0.0);

    // Environment returns to baseline: reference wins and challenger rolls back.
    auto baseline_outcomes = constant({0.0, 0.0, 0.0});
    std::array<std::uint64_t, kWindow> baseline_ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        baseline_ids[i] = 5000u + static_cast<std::uint64_t>(i);
    baseline_outcomes.manifest =
        EvaluationManifest::create(2u, 1u, SplitRole::validation, baseline_ids);
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.0, 0.0, 0.0}), baseline_outcomes);
    assert(result.state == State::rolled_back);
    assert(model.accepted() == model.reference());
    assert(ledger.decisions == 2u);

    // A further reversal cannot trigger a third decision on reused validation.
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), held_out);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(model.accepted() == model.reference());
    assert(ledger.decisions == 2u);
}

void stationary_batches_do_not_consume_validation_budget() {
    ValidationReuseLedger ledger{};
    const auto baseline = constant({0.0, 0.0, 0.0});
    MultiFeatureEvaluator model({}, 1u, 1u, &ledger);
    Trace result{};
    constexpr int kStationaryBatches = 24;
    for (int batch = 0; batch < kStationaryBatches; ++batch) {
        for (std::size_t i = 0; i < kWindow; ++i)
            result = model.observe(sample({0.03, -0.02, 0.01}), baseline);
        assert(result.state == State::observing);
        assert(!result.abstain);
        assert(model.accepted() == model.reference());
        assert(ledger.decisions == 0u);
    }
}

void long_run_exhausted_validation_budget_fails_closed_without_model_churn() {
    ValidationReuseLedger ledger{};
    const auto shifted = constant({0.4, 0.0, 0.0});
    MultiFeatureEvaluator model({}, 1u, 1u, &ledger);
    Trace result{};

    // Establish a candidate, then validate a return to the reference.
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.4, 0.0, 0.0}), shifted);
    assert(result.state == State::promoted);
    assert(model.accepted()[0] > 0.0);

    auto baseline = constant({0.0, 0.0, 0.0});
    std::array<std::uint64_t, kWindow> baseline_ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        baseline_ids[i] = 9000u + static_cast<std::uint64_t>(i);
    baseline.manifest =
        EvaluationManifest::create(2u, 1u, SplitRole::validation, baseline_ids);
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.0, 0.0, 0.0}), baseline);
    assert(result.state == State::rolled_back);
    assert(model.accepted() == model.reference());
    assert(ledger.decisions == 2u);

    // Sustain a strong reversal over many complete batches. Once the
    // independent-evaluation budget is exhausted, every completed batch
    // must abstain rather than silently adapt or oscillate.
    constexpr int kAdditionalBatches = 16;
    int provenance_abstentions = 0;
    for (int batch = 0; batch < kAdditionalBatches; ++batch) {
        for (std::size_t i = 0; i < kWindow; ++i)
            result = model.observe(sample({0.4, 0.0, 0.0}), shifted);
        assert(result.state == State::invalid);
        assert(result.cause == Cause::evaluation_provenance);
        assert(result.abstain);
        ++provenance_abstentions;
        assert(model.accepted() == model.reference());
        assert(ledger.decisions == 2u);
    }
    assert(provenance_abstentions == kAdditionalBatches);
}

void validation_reuse_budget_survives_evaluator_recreation() {
    ValidationReuseLedger ledger{};
    const auto held_out = constant({0.4, 0.0, 0.0});
    Trace result{};
    {
        MultiFeatureEvaluator first({}, 1u, 1u, &ledger);
        for (int i = 0; i < 8; ++i)
            result = first.observe(sample({0.4, 0.0, 0.0}), held_out);
        assert(result.state == State::promoted);
        assert(ledger.decisions == 1u);
    }
    {
        MultiFeatureEvaluator recreated({}, 1u, 1u, &ledger);
        for (int i = 0; i < 8; ++i)
            result = recreated.observe(sample({0.4, 0.0, 0.0}), held_out);
        assert(result.state == State::promoted);
        assert(ledger.decisions == 2u);
        // A third evaluator cannot reset the caller-owned ledger's budget.
        MultiFeatureEvaluator third({}, 1u, 1u, &ledger);
        for (int i = 0; i < 8; ++i)
            result = third.observe(sample({0.4, 0.0, 0.0}), held_out);
        assert(result.state == State::invalid);
        assert(result.cause == Cause::evaluation_provenance);
        assert(result.abstain);
        assert(ledger.decisions == 2u);
    }
}

void validation_reuse_ledger_accepts_distinct_immutable_splits_within_global_budget() {
    ValidationReuseLedger ledger{};
    const auto original = constant({0.4, 0.0, 0.0});
    MultiFeatureEvaluator first({}, 1u, 1u, &ledger);
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = first.observe(sample({0.4, 0.0, 0.0}), original);
    assert(result.state == State::promoted);
    assert(ledger.decisions == 1u);

    HeldOut replacement = original;
    std::array<std::uint64_t, kWindow> ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        ids[i] = 3000u + static_cast<std::uint64_t>(i);
    replacement.manifest = EvaluationManifest::create(2u, 1u, SplitRole::validation, ids);
    MultiFeatureEvaluator changed_split({}, 1u, 1u, &ledger);
    for (int i = 0; i < 8; ++i)
        result = changed_split.observe(sample({0.4, 0.0, 0.0}), replacement);
    assert(result.state == State::promoted);
    assert(ledger.decisions == 2u);

    MultiFeatureEvaluator exhausted({}, 1u, 1u, &ledger);
    for (int i = 0; i < 8; ++i)
        result = exhausted.observe(sample({0.4, 0.0, 0.0}), original);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(ledger.decisions == 2u);
}

void validation_reuse_ledger_rejects_sample_overlap_under_new_split_id() {
    ValidationReuseLedger ledger{};
    const auto original = constant({0.4, 0.0, 0.0});
    MultiFeatureEvaluator first({}, 1u, 1u, &ledger);
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = first.observe(sample({0.4, 0.0, 0.0}), original);
    assert(result.state == State::promoted);
    assert(ledger.decisions == 1u);

    HeldOut relabeled = original;
    relabeled.manifest = EvaluationManifest::create(
        2u, 1u, SplitRole::validation, original.manifest.sample_ids());
    MultiFeatureEvaluator reused_samples({}, 1u, 1u, &ledger);
    for (int i = 0; i < 8; ++i)
        result = reused_samples.observe(sample({0.4, 0.0, 0.0}), relabeled);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(ledger.decisions == 1u);
}

void validation_reuse_ledger_rejects_dataset_version_mutation_under_same_split_id() {
    ValidationReuseLedger ledger{};
    const auto original = constant({0.4, 0.0, 0.0});
    MultiFeatureEvaluator first({}, 1u, 1u, &ledger);
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = first.observe(sample({0.4, 0.0, 0.0}), original);
    assert(result.state == State::promoted);
    assert(ledger.decisions == 1u);

    HeldOut changed_version = original;
    changed_version.manifest = EvaluationManifest::create(
        1u, 2u, SplitRole::validation, original.manifest.sample_ids());
    MultiFeatureEvaluator mutated({}, 1u, 1u, &ledger);
    for (int i = 0; i < 8; ++i)
        result = mutated.observe(sample({0.4, 0.0, 0.0}), changed_version);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(ledger.decisions == 1u);
}

void validation_reuse_ledger_rejects_sample_substitution_under_same_split_id() {
    ValidationReuseLedger ledger{};
    const auto original = constant({0.4, 0.0, 0.0});
    MultiFeatureEvaluator first({}, 1u, 1u, &ledger);
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = first.observe(sample({0.4, 0.0, 0.0}), original);
    assert(result.state == State::promoted);
    assert(ledger.decisions == 1u);

    HeldOut substituted = original;
    std::array<std::uint64_t, kWindow> ids{};
    for (std::size_t i = 0; i < kWindow; ++i)
        ids[i] = 4000u + static_cast<std::uint64_t>(i);
    // Deliberately retain the same split and dataset labels while changing
    // the actual sample population.
    substituted.manifest = EvaluationManifest::create(1u, 1u, SplitRole::validation, ids);
    MultiFeatureEvaluator changed_population({}, 1u, 1u, &ledger);
    for (int i = 0; i < 8; ++i)
        result = changed_population.observe(sample({0.4, 0.0, 0.0}), substituted);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(ledger.decisions == 1u);
}

void validation_reuse_ledger_rejects_outcome_mutation_under_same_manifest() {
    ValidationReuseLedger ledger{};
    const auto original = constant({0.4, 0.0, 0.0});
    MultiFeatureEvaluator first({}, 1u, 1u, &ledger);
    Trace result{};
    for (int i = 0; i < 8; ++i)
        result = first.observe(sample({0.4, 0.0, 0.0}), original);
    assert(result.state == State::promoted);
    assert(ledger.decisions == 1u);

    HeldOut changed_outcomes = original;
    changed_outcomes.values.fill({-0.4, 0.0, 0.0});
    // Keep every manifest field and sample identity unchanged while changing
    // the actual held-out targets.
    MultiFeatureEvaluator mutated({}, 1u, 1u, &ledger);
    for (int i = 0; i < 8; ++i)
        result = mutated.observe(sample({0.4, 0.0, 0.0}), changed_outcomes);
    assert(result.state == State::invalid);
    assert(result.cause == Cause::evaluation_provenance);
    assert(result.abstain);
    assert(ledger.decisions == 1u);
}

void evidence_quality_states_are_not_confidence_scores() {
    MultiFeatureEvaluator model;
    Trace result{};
    // No residual crosses the declared threshold: support is insufficient.
    for (int i = 0; i < 8; ++i)
        result = model.observe(sample({0.05, 0.0, 0.0}), constant({0.0, 0.0, 0.0}));
    assert(result.features[0].evidence_quality == EvidenceQuality::insufficient_support);
    assert(result.features[0].changed_count == 0);
    assert(result.features[0].support_fraction == 0.0);
    assert(!result.features[0].drift);

    // Five of eight deviations are only partial support, not persistent drift.
    MultiFeatureEvaluator partial;
    for (int i = 0; i < 5; ++i)
        result = partial.observe(sample({0.3, 0.0, 0.0}), constant({0.0, 0.0, 0.0}));
    for (int i = 0; i < 3; ++i)
        result = partial.observe(sample({0.0, 0.0, 0.0}), constant({0.0, 0.0, 0.0}));
    assert(result.features[0].evidence_quality == EvidenceQuality::partial_support);
    assert(result.features[0].changed_count == 5);
    assert(std::fabs(result.features[0].support_fraction - 0.625) < 1e-12);
    assert(!result.features[0].drift);
    assert(partial.accepted() == Features{});
}

void contradictory_directional_evidence_cannot_promote() {
    MultiFeatureEvaluator model;
    Trace result{};
    for (int i = 0; i < 8; ++i) {
        const double value = (i % 2 == 0) ? 0.3 : -0.3;
        result = model.observe(sample({value, 0.0, 0.0}), constant({0.0, 0.0, 0.0}));
    }
    assert(result.state == State::observing);
    assert(result.features[0].changed_count == 8);
    assert(result.features[0].positive_count == 4);
    assert(result.features[0].evidence_quality == EvidenceQuality::contradictory);
    assert(!result.features[0].drift);
    assert(model.accepted() == Features{});
}

} // namespace

int main() {
    feature_attribution_updates_only_changed_dimension();
    transient_does_not_trigger_persistent_drift();
    low_quality_invalid_and_out_of_support_abstain();
    route_and_calibration_changes_are_not_learned();
    held_out_regression_rejects_without_promotion();
    pooled_improvement_cannot_hide_condition_regression();
    reference_wins_and_rolls_back_feature_challenger();
    hysteresis_neutral_band_prevents_small_score_reversal();
    trace_exposes_evidence_quality_and_model_disagreement();
    contradictory_directional_evidence_cannot_promote();
    evidence_quality_states_are_not_confidence_scores();
    held_out_provenance_must_be_disjoint_and_unique();
    evaluation_manifest_rejects_wrong_role_and_missing_identity();
    validation_reuse_budget_survives_evaluator_recreation();
    oscillating_environment_rolls_back_then_fails_closed();
    stationary_batches_do_not_consume_validation_budget();
    long_run_exhausted_validation_budget_fails_closed_without_model_churn();
    validation_reuse_ledger_accepts_distinct_immutable_splits_within_global_budget();
    validation_reuse_ledger_rejects_sample_overlap_under_new_split_id();
    validation_reuse_ledger_rejects_dataset_version_mutation_under_same_split_id();
    validation_reuse_ledger_rejects_sample_substitution_under_same_split_id();
    validation_reuse_ledger_rejects_outcome_mutation_under_same_manifest();
    return 0;
}
