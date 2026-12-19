// Research-only durable-lifecycle state-machine simulation.
// This deliberately models transactional semantics in memory; it is not a
// durable storage implementation and is not linked to the production DSP.
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <utility>

namespace {

enum class Role { adaptation, validation, final_test };
enum class Outcome { none, promoted, retained, rolled_back, abstained };
enum class FaultPoint { none, before_commit, after_commit };

struct Manifest {
    std::string id;
    std::string dataset_version;
    std::string digest;
    Role role = Role::adaptation;
    std::array<std::uint64_t, 4> sample_ids{};
};

struct Comparison {
    std::string candidate_id;
    std::string parent_model_version;
    std::string policy_version;
    std::string validation_manifest_id;
};

struct Decision {
    std::string id;
    Comparison comparison;
    Outcome outcome = Outcome::none;
    std::string resulting_model_version;
};

struct State {
    std::string lifecycle_id;
    std::uint64_t generation = 0;
    std::string reference_model_version;
    std::string accepted_model_version;
    std::string policy_version;
    bool pending = false;
    Comparison pending_comparison;
    std::map<std::string, Decision> decisions_by_comparison;
    std::map<std::string, std::string> consumed_manifest_to_comparison;
    std::map<std::string, std::array<std::uint64_t, 4>> validation_samples;
};

class TransactionalMemoryStore {
public:
    explicit TransactionalMemoryStore(State initial) : state_(std::move(initial)) {}

    // A failure before commit leaves state untouched. A failure after commit
    // models a lost acknowledgement: callers must recover by reading state,
    // not retrying as a fresh decision.
    bool commit(State next, FaultPoint fault) {
        if (fault == FaultPoint::before_commit) return false;
        state_ = std::move(next);
        return fault != FaultPoint::after_commit;
    }
    const State& read() const noexcept { return state_; }

private:
    State state_;
};

bool valid_manifest(const Manifest& m) {
    if (m.id.empty() || m.dataset_version.empty() || m.digest.empty() ||
        m.role != Role::validation) return false;
    for (std::size_t i = 0; i < m.sample_ids.size(); ++i) {
        if (m.sample_ids[i] == 0) return false;
        for (std::size_t j = i + 1; j < m.sample_ids.size(); ++j)
            if (m.sample_ids[i] == m.sample_ids[j]) return false;
    }
    return true;
}

bool same_comparison(const Comparison& a, const Comparison& b) {
    return a.candidate_id == b.candidate_id &&
           a.parent_model_version == b.parent_model_version &&
           a.policy_version == b.policy_version &&
           a.validation_manifest_id == b.validation_manifest_id;
}

std::string comparison_key(const Comparison& c) {
    return c.candidate_id + "|" + c.parent_model_version + "|" +
           c.policy_version + "|" + c.validation_manifest_id;
}

enum class BeginResult { started, already_pending, idempotent_decision, rejected };

BeginResult begin(State& next, const Comparison& c, const Manifest& m) {
    if (!valid_manifest(m) || c.candidate_id.empty() ||
        c.validation_manifest_id != m.id) return BeginResult::rejected;

    const auto key = comparison_key(c);
    const auto decided = next.decisions_by_comparison.find(key);
    if (decided != next.decisions_by_comparison.end())
        return same_comparison(decided->second.comparison, c)
            ? BeginResult::idempotent_decision : BeginResult::rejected;

    if (c.parent_model_version != next.accepted_model_version ||
        c.policy_version != next.policy_version) return BeginResult::rejected;

    // A retry of the exact in-flight comparison must recover its pending
    // state before the one-use manifest guard rejects a second consumption.
    if (next.pending) {
        return same_comparison(next.pending_comparison, c)
            ? BeginResult::already_pending : BeginResult::rejected;
    }

    const auto consumed = next.consumed_manifest_to_comparison.find(m.id);
    if (consumed != next.consumed_manifest_to_comparison.end())
        return BeginResult::rejected;

    // Validation samples must not overlap any previously consumed validation
    // population, even if a caller changes the split label.
    for (const auto& prior : next.validation_samples) {
        for (const auto old_id : prior.second)
            for (const auto new_id : m.sample_ids)
                if (old_id == new_id) return BeginResult::rejected;
    }

    next.pending = true;
    next.pending_comparison = c;
    next.consumed_manifest_to_comparison.emplace(m.id, key);
    next.validation_samples.emplace(m.id, m.sample_ids);
    return BeginResult::started;
}

bool finish(State& next, const Comparison& c, const std::string& decision_id,
            bool candidate_improves, FaultPoint fault,
            TransactionalMemoryStore& store) {
    if (!next.pending || !same_comparison(next.pending_comparison, c) ||
        decision_id.empty()) return false;

    const auto key = comparison_key(c);
    Decision d;
    d.id = decision_id;
    d.comparison = c;
    d.outcome = candidate_improves ? Outcome::promoted : Outcome::retained;
    if (candidate_improves) {
        d.resulting_model_version = c.candidate_id;
        next.accepted_model_version = c.candidate_id;
    } else {
        d.resulting_model_version = next.accepted_model_version;
    }
    ++next.generation;
    next.pending = false;
    next.pending_comparison = {};
    next.decisions_by_comparison.emplace(key, d);
    return store.commit(std::move(next), fault);
}

Manifest validation(std::string id, std::uint64_t first_sample) {
    Manifest m;
    m.id = std::move(id);
    m.dataset_version = "dataset-v1";
    m.digest = "digest-" + m.id; // Fixture token only; not a cryptographic digest.
    m.role = Role::validation;
    for (std::size_t i = 0; i < m.sample_ids.size(); ++i)
        m.sample_ids[i] = first_sample + i;
    return m;
}

State initial_state() {
    State s;
    s.lifecycle_id = "lifecycle-001";
    s.generation = 0;
    s.reference_model_version = "reference-v1";
    s.accepted_model_version = "reference-v1";
    s.policy_version = "policy-v1";
    return s;
}

void duplicate_request_is_idempotent() {
    TransactionalMemoryStore store(initial_state());
    auto m = validation("validation-1", 100);
    Comparison c{"candidate-1", "reference-v1", "policy-v1", m.id};
    State next = store.read();
    assert(begin(next, c, m) == BeginResult::started);
    assert(store.commit(next, FaultPoint::none));
    next = store.read();
    assert(finish(next, c, "decision-1", true, FaultPoint::none, store));
    const auto generation = store.read().generation;
    State retry = store.read();
    assert(begin(retry, c, m) == BeginResult::idempotent_decision);
    assert(store.read().generation == generation);
    assert(store.read().accepted_model_version == "candidate-1");
}

void same_validation_cannot_score_another_candidate_or_policy() {
    TransactionalMemoryStore store(initial_state());
    auto m = validation("validation-1", 200);
    Comparison c{"candidate-1", "reference-v1", "policy-v1", m.id};
    State next = store.read();
    assert(begin(next, c, m) == BeginResult::started);
    assert(store.commit(next, FaultPoint::none));
    next = store.read();
    assert(finish(next, c, "decision-1", false, FaultPoint::none, store));
    State retry = store.read();
    Comparison other{"candidate-2", "reference-v1", "policy-v1", m.id};
    assert(begin(retry, other, m) == BeginResult::rejected);
    other = {"candidate-2", "reference-v1", "policy-v2", m.id};
    assert(begin(retry, other, m) == BeginResult::rejected);
}

void relabelled_overlapping_validation_is_rejected() {
    TransactionalMemoryStore store(initial_state());
    auto first = validation("validation-a", 300);
    Comparison c{"candidate-1", "reference-v1", "policy-v1", first.id};
    State next = store.read();
    assert(begin(next, c, first) == BeginResult::started);
    assert(store.commit(next, FaultPoint::none));
    next = store.read();
    assert(finish(next, c, "decision-1", false, FaultPoint::none, store));
    auto overlap = validation("validation-b", 302);
    Comparison c2{"candidate-2", "reference-v1", "policy-v1", overlap.id};
    State retry = store.read();
    assert(begin(retry, c2, overlap) == BeginResult::rejected);
}

void process_recreation_preserves_pending_and_consumed_evidence() {
    TransactionalMemoryStore first_process(initial_state());
    auto m = validation("validation-restart", 400);
    Comparison c{"candidate-1", "reference-v1", "policy-v1", m.id};
    State pending = first_process.read();
    assert(begin(pending, c, m) == BeginResult::started);
    assert(first_process.commit(pending, FaultPoint::none));

    // New evaluator/process attaches to the same persisted store state.
    TransactionalMemoryStore restarted(first_process.read());
    State resumed = restarted.read();
    assert(begin(resumed, c, m) == BeginResult::already_pending);
    Comparison altered{"candidate-2", "reference-v1", "policy-v1", m.id};
    assert(begin(resumed, altered, m) == BeginResult::rejected);
}

void precommit_failure_does_not_consume_validation() {
    TransactionalMemoryStore store(initial_state());
    auto m = validation("validation-precommit", 500);
    Comparison c{"candidate-1", "reference-v1", "policy-v1", m.id};
    State next = store.read();
    assert(begin(next, c, m) == BeginResult::started);
    assert(!store.commit(next, FaultPoint::before_commit));
    assert(!store.read().pending);
    assert(store.read().consumed_manifest_to_comparison.empty());
    State retry = store.read();
    assert(begin(retry, c, m) == BeginResult::started);
}

void lost_ack_after_commit_recovers_without_second_decision() {
    TransactionalMemoryStore store(initial_state());
    auto m = validation("validation-aftercommit", 600);
    Comparison c{"candidate-1", "reference-v1", "policy-v1", m.id};
    State next = store.read();
    assert(begin(next, c, m) == BeginResult::started);
    assert(store.commit(next, FaultPoint::none));
    next = store.read();
    assert(!finish(next, c, "decision-1", true, FaultPoint::after_commit, store));
    // The acknowledgement was lost, but both decision and model pointer exist.
    assert(store.read().generation == 1);
    assert(store.read().accepted_model_version == "candidate-1");
    assert(store.read().decisions_by_comparison.size() == 1);
    State restarted = store.read();
    assert(begin(restarted, c, m) == BeginResult::idempotent_decision);
    assert(store.read().generation == 1);
}

void wrong_role_or_policy_or_parent_fails_closed() {
    TransactionalMemoryStore store(initial_state());
    auto m = validation("validation-role", 700);
    Comparison c{"candidate-1", "reference-v1", "policy-v1", m.id};
    auto adaptation = m;
    adaptation.role = Role::adaptation;
    State next = store.read();
    assert(begin(next, c, adaptation) == BeginResult::rejected);
    auto final_test = m;
    final_test.role = Role::final_test;
    assert(begin(next, c, final_test) == BeginResult::rejected);
    c.parent_model_version = "stale-parent";
    assert(begin(next, c, m) == BeginResult::rejected);
    c.parent_model_version = "reference-v1";
    c.policy_version = "unregistered-policy";
    assert(begin(next, c, m) == BeginResult::rejected);
}

} // namespace

int main() {
    duplicate_request_is_idempotent();
    same_validation_cannot_score_another_candidate_or_policy();
    relabelled_overlapping_validation_is_rejected();
    process_recreation_preserves_pending_and_consumed_evidence();
    precommit_failure_does_not_consume_validation();
    lost_ack_after_commit_recovers_without_second_decision();
    wrong_role_or_policy_or_parent_fails_closed();
    return 0;
}
