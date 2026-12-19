# Adaptive Evidence Lifecycle — Design Contract

## Status and scope

Design-only contract for the Psychic research branch. This document does not implement persistence, cryptographic verification, automatic learning, production integration, or callback-path behavior. It defines the next research milestone after the deterministic multi-feature adaptation harness.

The current harness demonstrates bounded candidate updates, rollback, drift-gated validation spending, and fail-closed behavior when a small caller-owned in-memory budget is exhausted. It does **not** yet provide a durable evidence lifecycle. In particular, a caller can replace or reset the ledger, manifest identity is caller-supplied, decisions are not transactionally bound to model artifacts, and the same validation split can currently be queried more than once. Those are explicit limitations, not solved properties.

## Design objective

Make each adaptation decision traceable to one immutable chain of evidence:

1. a known reference-model version;
2. a candidate derived from a declared adaptation-data generation;
3. a validation manifest created by a trusted dataset loader;
4. one bounded validation decision against that manifest and model lineage;
5. an append-only decision record;
6. an atomic promotion, retention, or rollback transition.

A process restart must resume the same lifecycle or fail closed. It must not silently mint a fresh validation budget.

## Identity model

The implementation should distinguish these identities. They are not interchangeable.

- **Lifecycle ID:** globally unique identifier for one adaptation campaign. It is created by the lifecycle owner, not by an evaluator instance.
- **Lifecycle generation:** monotonically increasing generation within a lifecycle. It advances only through a committed transition.
- **Reference model ID and version:** immutable identity of the stable baseline used for comparison.
- **Candidate ID and parent version:** identifies the proposed candidate and the accepted model from which it was derived.
- **Adaptation dataset ID, version, and manifest digest:** identifies the data used to fit the candidate.
- **Validation dataset ID, version, and manifest digest:** identifies held-out evidence used to evaluate that candidate. A manifest digest must cover canonicalized role, dataset identity/version, ordered or canonically sorted sample identities, target content, feature schema, units, and relevant preprocessing/configuration identity.
- **Decision ID:** unique, append-only identifier for one evaluation attempt and its outcome.
- **Runtime/configuration epoch:** identifies route, calibration, feature-extractor, and relevant processing configuration. A mismatch invalidates comparability; it is not environmental drift.

IDs and digests must be created or verified by a trusted loader/lifecycle owner. A plain integer supplied by an arbitrary caller is bookkeeping, not proof of provenance. Prefer a versioned canonical manifest encoding and a collision-resistant digest implemented with an approved, audited dependency or platform primitive. Do not invent a custom hash or claim authenticity from a digest alone.

## Dataset role separation

Every manifest has exactly one role:

- **Adaptation:** may contribute to candidate fitting; must never be scored as held-out validation for that candidate.
- **Validation:** may be used for a declared promotion/rollback decision under the lifecycle policy; must be disjoint from adaptation data and from every other validation population whose independence is claimed.
- **Final test:** protected evaluation only. It is not visible to candidate selection, threshold tuning, rollback policy tuning, or routine lifecycle decisions. Access is a separately authorized terminal evaluation event.

A manifest must bind the actual target/outcome values and preprocessing contract, not only sample IDs. Sample identity overlap is prohibited across roles and across validation generations where independence is claimed. Dataset version changes under an unchanged manifest identity are mutation and must be rejected.

## Validation decision policy

The next implementation must not merely enlarge the current two-decision counter.

- A validation manifest may be consumed at most once for a given candidate ID, parent model version, evaluation-policy version, and lifecycle generation.
- Repeating the same comparison is an idempotent read of the stored decision, not a new evaluation and not a way to generate a fresh promotion opportunity.
- A changed candidate, parent model, policy, target, preprocessing pipeline, or sample population requires a new explicit identity. It does not make old evidence independent; the lifecycle owner must require a genuinely fresh validation population before a new decision.
- A new validation population must have disjoint sample identities and an independently versioned manifest. A new split label alone is insufficient.
- A policy change invalidates comparability with prior decisions and requires a new policy version and fresh validation evidence.
- Exhaustion, missing provenance, identity conflict, interrupted state, or unavailable durable storage results in abstention. No fallback to an evaluator-owned in-memory budget is permitted in a durable lifecycle.

The decision budget is a governance limit, not a statistical sample-size argument. Its value must be declared by the evaluation policy and justified for the intended use; it must not be inferred from the current harness value of two.

## Transactional state machine

The lifecycle owner should persist the following states:

1. **Initialized:** lifecycle, reference version, policy version, and trusted dataset registry are fixed.
2. **Collecting:** adaptation evidence is accumulated under bounded resource and retention limits.
3. **Candidate sealed:** candidate artifact and adaptation manifest are immutable and content-addressed.
4. **Awaiting validation:** candidate, parent reference, policy, and fresh validation manifest are fixed before evaluation starts.
5. **Evaluated:** exactly one decision record exists for the comparison. It contains metrics, strata, uncertainty/calibration diagnostics where supported, provenance, and a decision reason.
6. **Promoted / retained / rolled back / abstained:** the accepted model pointer and lifecycle generation are committed atomically with the decision record.
7. **Superseded:** a later lifecycle generation exists; previous records remain auditable and immutable.

Required invariants:

- Never expose a candidate as accepted before its decision record and accepted-model pointer are durably committed together.
- Never consume a validation manifest before the comparison identity and pending-decision record are durably written.
- On crash recovery, a pending decision is either safely resumed as the same idempotent comparison or marked indeterminate and abandoned. It must not be silently rerun as a new decision.
- If storage cannot establish whether a decision was committed, fail closed and require operator-reviewed recovery.
- Rollback creates a new lifecycle generation and decision record; it does not erase the failed promotion or rewrite history.
- Reference-model identity, calibration provenance, safety limits, user settings, target definitions, and uncertainty semantics are immutable under adaptation.
- The callback/audio thread never reads mutable lifecycle storage and never waits for validation or adaptation work.

## Promotion and rollback evidence

Promotion and rollback criteria must be predeclared in a versioned policy. At minimum, record:

- pooled error and predeclared per-condition error;
- sample count and effective support for each reported stratum;
- candidate/reference paired comparison where applicable;
- uncertainty calibration metrics only when a valid calibration protocol and sufficient data exist;
- false-promotion and false-rollback behavior on synthetic fault-injection scenarios;
- detection delay, adaptation lag, rollback delay, and abstention frequency;
- all excluded samples and exclusion reasons.

A score difference without uncertainty analysis is not evidence of a statistically reliable improvement. Tiny synthetic fixtures can validate control flow and invariants only. They cannot justify perceptual thresholds, population-level claims, or deployment accuracy.

## Required adversarial and recovery tests

The implementation milestone is not complete until deterministic tests cover:

1. evaluator/process recreation with the same durable lifecycle state;
2. ledger reset/replacement attempt rejected by lifecycle identity and persisted generation;
3. duplicate decision request returns the original decision without spending evidence again;
4. same validation manifest cannot evaluate a second candidate or policy version;
5. fresh validation manifest is accepted only when its sample population is disjoint and provenance is valid;
6. split-label relabeling and dataset-version mutation rejected;
7. changed target content, feature schema, units, preprocessing, or manifest digest rejected;
8. adaptation/validation/final-test role leakage rejected;
9. interrupted writes before and after decision commit recover deterministically;
10. accepted-model pointer and decision record cannot diverge after crash recovery;
11. rollback appends a new generation and preserves the prior promotion record;
12. exhausted, missing, corrupt, or unavailable lifecycle state abstains without model churn;
13. route/calibration/configuration epoch changes invalidate evidence comparability;
14. stationary monitoring does not spend validation evidence;
15. repeated drift cannot cause repeated scoring of the same held-out set.

Tests should include a simple in-memory transactional store abstraction first, with explicit failure injection at every commit boundary. That abstraction validates state-machine behavior; it is not a substitute for selecting and reviewing a real durable storage mechanism.

## Implementation sequence

1. Define strongly typed lifecycle, candidate, model-version, policy-version, manifest-digest, and decision identities.
2. Define a deterministic canonical manifest representation and test vectors. Use an approved digest implementation only after dependency/license review.
3. Add an append-only lifecycle record model and an in-memory transactional store with injected crash/failure points.
4. Implement idempotent decision creation and one-use validation binding per candidate/model/policy lineage.
5. Add model-pointer transaction and deterministic recovery tests.
6. Integrate the lifecycle owner with the existing offline evaluator only. Keep the existing harness clearly labeled as a non-durable test fixture until the new contract is implemented.
7. Separately review durable storage, concurrency, access control, retention, and auditability before any production use.

## Exit criteria

The milestone passes only when the lifecycle can survive evaluator recreation and simulated process interruption without resetting evidence budgets, reusing held-out samples, losing decision history, or exposing an unvalidated candidate. All state transitions must be deterministic and auditable. A successful synthetic test suite demonstrates implementation invariants—not human perceptual accuracy or production readiness.
