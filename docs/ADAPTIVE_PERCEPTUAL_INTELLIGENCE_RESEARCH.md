# Adaptive Perceptual Intelligence — Research Architecture

## Status

Design proposal for the Psychic research branch. This document authorizes no production integration, audio-callback work, persistent personal profiling, or automatic changes to user-controlled settings. The first implementation is an offline/worker-side evaluator using deterministic synthetic observations and explicit ground truth.

## Objective

Psychic should adapt to changing acoustic conditions and correct demonstrable model error rather than depend solely on fixed, human-selected thresholds. Adaptation must remain evidence-led: the system must detect when its assumptions stop fitting, distinguish environmental novelty from sensor or pipeline faults, make bounded updates, and verify that those updates improve subsequent predictions.

“Self-correcting” does not mean unconstrained online learning. It means a measurable loop with explicit uncertainty, update eligibility, independent evaluation, rollback, and abstention.

## Core architecture: stable reference plus adaptive challenger

Maintain two logically separate model states:

- **Reference model:** a versioned, stable baseline with known configuration and evaluation history. It is not silently modified by online adaptation.
- **Adaptive candidate:** a bounded set of parameters or model state updated by an adaptation worker. It is provisional until it passes validation.

For each observation, evaluate both models against the same valid features and retain:
- prediction, confidence/uncertainty, support status, and model/configuration version;
- observed input-quality and calibration status;
- prediction residual when a valid target or later outcome is available;
- novelty/drift diagnostics and the reason for any abstention.

The candidate may be promoted only through an explicit validation gate. Keep the previous accepted model available for immediate rollback.

The offline evaluator's split contract uses an immutable manifest carrying a nonzero split identity, dataset version, role, and unique nonzero sample identities. The adaptation gate accepts validation-role manifests only; adaptation and final-test roles are rejected. Training and validation sample identities must be disjoint within the active evidence window. Evaluation occurs only after complete, non-overlapping evidence batches. The harness accepts a caller-owned reuse ledger bound to one validation split identity, dataset version, exact ordered sample-ID population, and exact held-out target values; substituting samples or mutating targets under unchanged caller-supplied split labels is rejected. Sharing that ledger across evaluator instances prevents ordinary evaluator recreation from resetting its two-decision budget. A third decision, or an attempt to substitute another split/dataset identity, abstains with an evaluation-provenance reason. The default evaluator-owned ledger is only a convenience for isolated tests. This is a deliberately small harness budget, not a statistically justified universal limit. The caller-owned record is still only in memory in this test harness: no durable storage, atomic persistence, cross-process coordination, model-version binding, or tamper resistance is implemented. A production owner must persist and transactionally update a reuse ledger across restarts, bind it to model/split/dataset versions the exact sample population and target content (preferably via a canonical, versioned manifest/content digest), and define recovery behavior for interrupted writes. This is a software-level contract, not cryptographic proof of dataset origin: a trusted dataset loader must eventually construct manifests from a versioned split artifact. A repeatedly queried validation set can become part of the tuning loop and must not be described as an untouched final test set.

## Feedback loop

1. **Measure input quality.** Validate channel alignment, sample rate, clipping, missing data, calibration compatibility, feature validity, and analysis-window support. Invalid input is not evidence of a new acoustic class.
2. **Predict before updating.** Record the reference and candidate predictions before any parameter change. This prevents an update from rewriting its own evidence.
3. **Measure surprise.** Compute bounded, feature-specific prediction residuals and distribution-shift statistics. Track both instantaneous surprise and sustained deviation; one transient must not trigger model retraining.
4. **Classify the cause.** Distinguish at least: input/sensor fault, calibration or route change, known-condition variation, persistent distribution drift, unsupported novelty, and model disagreement. If the cause cannot be separated, mark it unresolved and abstain from adaptation.
5. **Propose a bounded update.** Update only parameters with an explicit adaptation rule, declared bounds, learning-rate schedule, and minimum evidence requirement. Never alter safety limits, validity thresholds, calibration provenance, or user settings through an unconstrained learner.
6. **Validate out of sample.** Compare the candidate with the stable reference on held-out observations that were not used to fit the update. Evaluate prediction error, calibration of uncertainty, false novelty alarms, missed drift, stability, and regression by condition.
7. **Promote, retain, or roll back.** Promote only if predeclared acceptance criteria are met and no protected invariant regresses. Otherwise retain the reference and record rejection reason. A candidate that cannot be validated remains provisional.
8. **Continue monitoring.** After promotion, keep monitoring residuals and drift. Repeated surprise should reduce confidence and can trigger rollback; it must not cause ever-faster uncontrolled adaptation.

## What may adapt

Candidate parameters may include bounded nuisance compensation and context-conditioned statistical baselines where the input evidence supports them, for example:
- slowly varying feature normalization under verified stable sensor conditions;
- noise-floor and background-statistic estimates with bounded attack/release;
- context-specific distributions for feature reliability;
- model weights only after there is a legitimate target/outcome signal and held-out evaluation.

What must not self-modify:
- safety and resource limits;
- channel identity, polarity, timing, or calibration metadata;
- the definition of ground truth;
- uncertainty/abstention semantics;
- protected user preferences or explicit settings;
- the stable reference model without a versioned promotion event.

Synthetic labels can verify software behavior, invariants, and recovery logic. They cannot establish human perceptual truth. Perceptual model weights require suitable published data or ethically collected listener outcomes, with stimulus and measurement metadata, and held-out validation.

## Surprise, novelty, and drift

Do not collapse these into one threshold.

- **Novelty:** an observation lies outside the supported region of the current model or training/evaluation envelope.
- **Drift:** a sustained change in the distribution of otherwise valid observations or prediction residuals.
- **Surprise:** a large residual for a particular observation.
- **Fault:** evidence that the measurement chain or input contract is invalid or has changed.

Use complementary signals: robust per-feature residuals, rolling distribution summaries, change-point evidence, and model disagreement. Require persistence, sufficient effective sample support, and directional consistency before declaring drift. Preserve feature-wise attribution so the system can say what changed rather than emit a single opaque anomaly score. Contradictory directional evidence remains unresolved/surprising; it must not become a model-update trigger.

An unknown sound should initially produce “unsupported/uncertain,” not a forced known-class label. The system may collect bounded, non-identifying feature statistics for later evaluation only where an explicit data-retention policy permits it. Raw audio retention is off by default.

## Confidence and abstention

Every adaptive output must carry:
- model version and adaptation-state version;
- input validity and calibration status;
- confidence or uncertainty with a documented interpretation;
- support/novelty/drift state;
- whether the candidate or reference produced the result;
- reason codes for abstention or degraded operation.

Confidence must not increase merely because the model has adapted. It must be evaluated against held-out outcomes and reported only with a documented calibration method and validation population. A heuristic residual score, evidence-coverage fraction, input-quality gate, or ordinal evidence label is not a calibrated probability and must never be exposed as one. Keep evidence coverage, directional consistency, input validity, model disagreement, and calibrated predictive confidence as separate fields. Out-of-distribution inputs, unresolved sensor changes, insufficient or contradictory evidence, and model disagreement must be able to lower confidence or produce `not_observable` / unsupported status.

For deterministic diagnostics, an ordinal evidence-quality state may distinguish `insufficient_support`, `partial_support`, `contradictory`, and `consistent_support`. A support fraction describes only the share of observations crossing a declared residual threshold; it is not confidence. Persistent drift requires both adequate coverage and a consistent dominant direction. Alternating deviations must not qualify as a sustained directional shift.

## Evaluation protocol

Build deterministic tests before online adaptation:
1. Stationary baseline: no unnecessary parameter drift.
2. Known gradual change: bounded tracking with measured lag and error.
3. Abrupt change: detect change, lower confidence, and avoid unstable overreaction.
4. One-off transient: no persistent model update.
5. Sensor gain, polarity, channel mapping, clock, or calibration change: diagnose input-chain change rather than mislearn the environment.
6. Out-of-support observation: abstain and preserve reference state.
7. Misleading feedback / corrupted labels: reject candidate or roll it back.
8. Candidate regression: reference wins on held-out evaluation and remains active.
9. Recovery: after conditions return, candidate/reference state recovers without oscillation. The current synthetic test covers one promotion, a return-to-reference rollback, and fail-closed behavior on a further reversal when the validation budget is exhausted; it does not establish a general hysteresis controller or stability under arbitrary real-world oscillation.
10. Reproducibility: fixed seed and configuration produce deterministic update and decision traces.

Report false-alarm rate, missed-change rate, detection delay, adaptation lag, pooled and per-condition held-out error before/after, rollback rate, and uncertainty calibration. Define condition strata before evaluation; do not create or tune strata after inspecting candidate results. Do not report accuracy without a declared target and test distribution. The current synthetic evaluator deliberately uses disjoint eight-observation batches and permits at most two validation decisions per caller-owned ledger bound to immutable split identity, dataset version, exact ordered sample IDs, and exact held-out target values. Stationary batches that contain no consistent directional drift evidence do not consume this scarce validation budget; a completed batch spends a decision only when it is eligible to trigger promotion or rollback. A deterministic 24-batch stationary-run test protects this behavior, while a separate 16-batch post-exhaustion reversal test verifies fail-closed abstention without model churn. The bounded ledger can hold two distinct validation splits, allowing a promotion and a rollback decision without mutating a prior split; split identities cannot be reused with changed dataset versions, and sample populations must be disjoint across ledger entries. Promotion and rollback use separate minimum held-out improvement margins, with a neutral band in which neither model is switched; current numeric margins are synthetic mechanics fixtures, not perceptually calibrated values. This bounds repeated queries across evaluator recreation when the owner shares the ledger, but does not replace durable production persistence, model-version binding, canonical content digests, or a separately protected final-test split.

## Runtime boundary

Initial implementation remains offline/worker-side. Any future live deployment requires a separate design review.

- The audio callback performs only bounded feature capture/measurement already approved for that path. It does not train, allocate, lock, perform I/O, or run change-point/model-selection searches.
- Adaptation and validation run on a worker with fixed resource budgets and bounded history.
- Publish only a validated immutable snapshot using a lifetime-safe mechanism. Atomic pointer exchange alone is insufficient if a reader can still access reclaimed memory.
- The callback must never wait for the learner. If no valid snapshot is available, use the last accepted reference or abstain.
- Telemetry contains bounded aggregate features and reason codes, not raw audio by default.

## Milestones

1. **Evaluation contract:** define observation, prediction, residual, support, and outcome records with explicit units and provenance.
2. **Deterministic drift harness:** implement the ten synthetic scenarios above without modifying production behavior.
3. **Reference/challenger evaluator:** run existing psychoacoustic candidates side by side and score them on held-out conditions.
4. **Bounded adaptation prototype:** start with one low-risk statistical parameter, with fixed limits and a no-update mode.
5. **Promotion and rollback:** prove candidate rejection, promotion, rollback, and reproducibility.
6. **External validation:** compare against published or properly collected perceptual outcomes before making human-perception claims.
7. **Runtime review:** only after offline evidence, separately assess worker scheduling, snapshot lifetime, memory bounds, and callback isolation.

## Acceptance principle

Psychic is not considered adaptive merely because a parameter changes over time. It is adaptive only when it detects a change, identifies whether adaptation is justified, updates within declared bounds, improves held-out performance, preserves uncertainty, and can reject or reverse a harmful update.