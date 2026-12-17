# Contributing to Psychic

Psychic is a multi-specialist audio-character research platform. Contributors may work on individual specialists or shared infrastructure, but specialist datasets, taxonomies, evaluation and release decisions remain independently governed.

## Before contributing

1. Read the [multi-specialist platform architecture](docs/MULTI_SPECIALIST_PLATFORM_ARCHITECTURE.md).
2. Read the relevant specialist guide before changing its labels, features, data or training pipeline.
3. Open an issue or discussion for substantial work so scope, owner and acceptance criteria are clear.
4. Work on a feature branch and submit a pull request. Do not push directly to `main`.

## Contribution areas

- **Annotation and listening:** create blinded human reviews using the current specialist guide. Preserve evidence notes, confidence, reviewer identity, timestamps and provenance. Do not view or copy silver suggestions into gold decisions.
- **Data and provenance:** improve source adapters, licence verification, deduplication, artist identity normalization and dataset validation. Track-level rights evidence is mandatory; uncertain rights mean hold, not accept.
- **Specialist research:** propose taxonomy revisions, feature definitions and evaluation methods within the specialist's scope. Version changes that alter label or feature meaning.
- **Engineering and infrastructure:** improve shared schemas, CI, resumable workflows, registry and tooling without coupling specialist-specific feature semantics.
- **Evaluation and quality:** audit splits, leakage, class support, calibration and failure cases. Validation/test results must use eligible human-gold records only.

## Data and safety rules

- Never upload raw audio to Psychic repositories, datasets, issues, pull requests or artifacts. Audio may be processed transiently only under the approved source and licence policy.
- Preserve the distinction between silver and human gold. Silver never becomes gold automatically and never satisfies human-gold minimums.
- Keep artist identities grouped across train, validation and test. Do not weaken leakage checks to increase sample counts.
- Retain human `indeterminate` labels for audit; exclude them from class fitting and class-based metrics unless a specialist task explicitly changes that policy.
- Do not infer specialist labels from genre, artist, title or platform tags.
- Do not change Resonate playback, EQ, routing or controls. Any future integration starts in read-only shadow mode and requires separate approval.
- Treat the Psychic GitHub repository and the rhythm/percussion dataset as public. Never commit secrets, private personal data, private audio, or material that is not cleared for public release.

## Security and access

- Use your own GitHub identity and organization membership; never share personal access tokens or accounts.
- Request only the minimum access needed for the assigned work. Read-only access is sufficient for review and annotation-guide feedback; write access should be limited to contributors actively maintaining code or a specialist workflow.
- Store credentials only in GitHub Actions secrets or the relevant provider's secret manager. Never paste tokens into chat, issues, notebooks, pull requests or source files.
- Dataset write credentials should be scoped to the specific specialist repository where the provider supports it. Do not reuse a bass-dataset credential for rhythm/percussion.
- Report suspected credential exposure or security issues privately using the repository's security reporting instructions.

## Branches and pull requests

Suggested branch prefixes: `docs/`, `feature/`, `fix/`, `data/`, `research/`.

Every pull request should explain:
- the problem and intended outcome;
- the specialist(s) and files affected;
- data/provenance implications, if any;
- tests or validation performed;
- taxonomy/schema/version changes;
- known limitations and rollback considerations.

Keep changes focused. Add tests for schema, provenance, split, retry and safety behaviour where applicable. CI must pass before merge. A successful workflow is not evidence that a model is scientifically valid or deployable.

## Ownership boundaries

- A specialist maintainer may propose changes to that specialist's taxonomy, feature schema, data and training workflow.
- Shared-platform maintainers review changes to common contracts, registry, orchestration and CI.
- Cross-specialist changes require review from the affected specialist maintainers.
- No contributor may promote a specialist to validated/deployable status by editing a lifecycle field alone; release gates require auditable evidence and explicit maintainer approval.

## Getting started

When you join, introduce your GitHub handle, the area you want to help with, and your relevant experience. A maintainer will agree on a bounded first task and the minimum access required.
