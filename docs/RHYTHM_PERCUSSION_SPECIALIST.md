# Rhythm and Percussion Specialist — Architecture

## Purpose

Add a second independent Psychic specialist focused on rhythm and percussion character. The existing Hugging Face account and bass model remain the bass specialist. The rhythm specialist has a separate dataset repository, acquisition history, label taxonomy, feature contract, training runs, evaluation reports, and model artifacts.

This is a design and implementation boundary, not a claim that a second account or model has already been provisioned.

## Specialist boundaries

- Bass specialist: bass character only; existing corpus, labels, trainer, and evaluation remain unchanged.
- Rhythm/percussion specialist: rhythmic and percussive character only.
- Each specialist owns its own gold labels, silver candidates, splits, training gates, and model version.
- No specialist may silently relabel or promote another specialist's data.
- A future Psychic coordinator may consume specialist predictions, but only after each specialist independently passes gold-only validation and test gates.
- No specialist may control Resonate playback or EQ. Any future Resonate connection begins in shadow mode.

## Initial rhythm/percussion task

The first task is broad perceptual characterization, not beat tracking, genre classification, or transcription. Proposed initial human-review labels:

- `kick_dominant`: kick drum provides the most salient rhythmic/percussive weight.
- `snare_backbeat_dominant`: snare or backbeat attacks are the most salient.
- `percussion_dense`: layered percussion, hats, shakers, cymbals, or frequent transient events dominate.
- `rhythm_balanced`: no single listed percussion role clearly dominates.
- `indeterminate`: insufficient evidence or ambiguous character; retain in the review corpus but exclude from classifier fitting and bass/rhythm class metrics.

These are provisional operational labels. Before large-scale collection, run a small listening pilot, refine definitions with examples and counterexamples, and freeze a versioned taxonomy. Do not infer these labels from genre names alone.

## Data and account layout

Recommended logical repositories:

- Existing bass account: current bass feature/gold/silver corpus and bass model artifacts.
- Rhythm contributor account: a dedicated private Hugging Face dataset repository for rhythm/percussion features, provenance, silver candidates, and gold-review exports.
- Central Psychic repository: schemas, validators, workflow orchestration, specialist registry, evaluation contracts, and approved model manifests.

The rhythm account is a contributor and independent training workspace, not a way to evade Hugging Face rate limits or terms. Respect each service's quotas. Use separate, narrowly scoped tokens stored as GitHub Actions secrets; never put tokens in source, logs, artifacts, or chat. Do not share account passwords. Prefer organization/team access or repository-scoped tokens where supported.

## Common record envelope

Every specialist record should carry a common envelope:

- `schema_version`
- `specialist_id` (for example, `rhythm_percussion`)
- `taxonomy_version`
- stable `record_id`
- source identifier and source page URL
- track identifier, artist identity, and normalized artist key
- verified licence identifier, canonical licence URL, and HTTPS evidence URL
- acquisition batch/run identifier and contributor identifier
- feature extractor name/version and feature vector
- label and label origin (`human_gold`, `silver`, or `indeterminate`)
- reviewer, review timestamp, and confidence for human reviews
- artist-group split assignment
- deduplication keys and provenance status

Specialist-specific feature names and labels must be namespaced. Preserve source provenance when records are copied into the central aggregation layer.

## Feature contract

Do not reuse the bass model's 19-feature vector as if it were a rhythm representation. Design and validate rhythm-specific features, potentially including onset density, transient strength/distribution, periodicity/stability, kick-like low-frequency onset evidence, snare-like broadband attack evidence, and high-frequency percussion activity.

Feature definitions must be documented, deterministic, versioned, tested against representative audio, and computed under the existing raw-audio handling rules. Raw audio remains transient and is never uploaded to Hugging Face.

## Training and evaluation gates

- Maintain artist-grouped train/validation/test splits.
- Only human gold labels count toward minimum class coverage.
- Require at least five human gold training examples per required class before fitting a classifier; silver cannot satisfy this gate.
- Report gold-only validation and test metrics, per-class precision/recall/F1, support, confusion matrix, and coverage.
- Keep `indeterminate` in the review corpus but exclude it from classifier fitting and class metrics.
- Do not publish a deployable model when any required class gate or evaluation gate fails.
- Version taxonomy, feature contract, dataset snapshot, trainer, and model together for reproducibility.

## Staged rollout

1. **Taxonomy pilot:** manually review a small, diverse set; refine definitions and measure reviewer agreement.
2. **Account and repository provisioning:** create the dedicated private dataset repository and narrowly scoped write credential; add it as a GitHub Actions secret only after the workflow contract is ready.
3. **Feature research:** implement rhythm-specific features and tests; do not start bulk acquisition yet.
4. **Small acquisition and review:** verify licence evidence, artist exclusions, deduplication, checkpoint/resume, and gold review end to end.
5. **Independent training:** train and evaluate only after gold coverage gates pass.
6. **Central registry:** ingest signed/verified manifests and evaluation summaries; keep model artifacts and corpora separate.
7. **Optional ensemble:** combine specialist outputs only after independent validation; expose uncertainty and abstain when evidence is weak.

## Operational safeguards

- Keep acquisition concurrency serialized until durable chunking and shared-writer behaviour are proven safe.
- Use bounded network retries, batched durable checkpoints, and resumable discovery/extraction.
- Do not increase acquisition limits as part of this architecture change.
- Enforce CC0-1.0 and CC-BY-4.0 policy only where the acquisition path fully verifies the track-level licence and attribution obligations. Fail closed on incomplete evidence.
- Never upload raw audio.
- Keep silver and gold separate; never auto-promote silver to gold.
- No changes to Resonate or its playback/EQ behaviour.
