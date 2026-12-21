# Rights-Cleared Human Audio Learning Contract

**Status:** architecture contract for future data onboarding; no human-recording corpus is currently approved or present.

## Purpose

Allow Psychic specialists to learn from real recordings and human perceptual judgements without confusing synthetic construction truth, DSP measurements, model-generated suggestions, and human labels. This contract applies to the Spatial & Production Specialist first and may be adapted by other specialists without sharing their taxonomies or model artifacts.

## Non-negotiable intake gate

A recording is ineligible for learning until its individual record has all required provenance fields and a reviewer has approved the rights decision. Public availability, a dataset-level licence, a source URL, or a contributor's assertion alone is insufficient.

Each recording record must preserve:

- stable recording and acquisition-batch identifiers;
- source URL or documented offline source, source owner/contributor, acquisition date, and method;
- exact licence or written permission, canonical terms URL or permission evidence, and the permitted uses;
- whether redistribution, local analysis, derived-feature publication, model training, and commercial use are each permitted;
- required attribution text and any share-alike, non-commercial, or other conditions;
- consent/release status for identifiable people or performances where applicable;
- a rights-review status, reviewer, timestamp, and evidence reference;
- retention/deletion deadline and an auditable withdrawal/deletion procedure.

Fail closed on missing, conflicting, expired, or ambiguous rights. Do not infer permission from a platform's ability to stream or download a recording.

## Audio handling boundary

- Raw audio is processed locally in a controlled, access-limited workspace.
- Raw recordings, stems, excerpts, and waveform caches are not committed to GitHub or uploaded to Hugging Face.
- The default pipeline extracts versioned features and stores only permitted metadata, labels, provenance, and derived records.
- If a future experiment genuinely requires raw-audio storage or transfer, it needs a separate explicit approval, storage/security/retention design, and rights review before implementation.
- Do not log audio, personal data, access tokens, or sensitive contributor details.
- Keep source identity and any personal information in a restricted provenance store; training tables use stable pseudonymous IDs.
- Honour withdrawal requests by tracing affected derived records, splits, models, and artifacts; retrain or invalidate affected outputs where required by the permission terms.

## Human annotation contract

For spatial recordings, human judgements are separate from generator construction truth and DSP proxies. Each annotation must include:

- specialist and taxonomy version;
- recording ID and reproducible excerpt locator (timestamps/sample range);
- one independent judgement per supported dimension: width, depth, placement, movement, ambience, and source separation;
- an explicit `not_observable` / `indeterminate` option for every dimension;
- confidence and a short evidence note;
- reviewer pseudonymous ID, review timestamp, and annotation protocol version;
- label origin (`human_gold`, `silver`, or `synthetic_construction`), never silently interchangeable.

Reviewers must be blinded to model predictions and silver suggestions. A second independent review subset should measure agreement and expose ambiguous definitions. Disagreements are retained, not silently overwritten; adjudication is separately recorded. Do not infer labels from genre, artist, title, equipment metadata, or DSP measurements.

## Leakage-resistant evaluation

- Freeze the taxonomy and feature schema before collecting a confirmatory gold set.
- Split by the strongest available grouping identity (for example, recording/session, source asset, performer/artist, room, or capture device) so near-duplicate excerpts cannot cross partitions.
- Keep validation and test labels inaccessible to fitting, threshold calibration, and feature selection.
- Maintain separate synthetic-construction, human-gold, and silver partitions and report each separately.
- Only human-gold labels can support perceptual model promotion. Synthetic data can test implementation and controlled signal recovery; it cannot satisfy human-gold coverage gates.
- Report per-dimension support, class/ordinal metrics as appropriate, calibration, coverage, abstention, subgroup performance, and confidence intervals.
- A model must preserve dimension-specific uncertainty and abstain where the recording or annotation cannot support a judgement.

## Learning lifecycle

1. Rights and consent review; reject ineligible sources before extraction.
2. Local transient audio inspection and versioned feature extraction.
3. Independent human annotation with blinded review and provenance.
4. Schema, rights, duplicate, and split-leakage validation.
5. Gold-only training/validation/test gates for the relevant specialist.
6. Candidate-vs-reference comparison on untouched validation evidence.
7. Final held-out test exactly once after candidate selection is frozen.
8. Versioned model manifest linking taxonomy, extractor, dataset snapshot, rights-policy version, trainer, and evaluation report.
9. Withdrawal and rollback support for affected data/model versions.

## Specialist isolation

Spatial labels and models remain separate from rhythm/percussion and bass labels and models. The Rhythm/ Percussion Specialist must use its own taxonomy, feature contract, gold set, split policy, and model version. A coordinator may consume independently validated outputs later, but no specialist may relabel or promote another specialist's records.

## Current limitation

This document prepares an auditable path; it does not create a dataset, grant rights, collect recordings, or make any model human-validated. The current spatial workspace remains a synthetic/DSP research pipeline. Real-recording learning starts only after eligible recordings and human-gold annotations exist and the owner approves the acquisition workflow.
