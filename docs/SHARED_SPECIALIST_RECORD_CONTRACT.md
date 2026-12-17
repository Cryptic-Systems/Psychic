# Shared Specialist Manifest and Record Contract

**Status:** draft for review; **contract version:** `psychic-record-envelope-v0.1`  
**Compatibility:** additive foundation only. Existing bass and rhythm records are not migrated or rewritten by this change.

## Goals

The common contract makes records portable between independently governed specialists without forcing a shared taxonomy or feature vector. It standardizes identity, provenance, annotation origin, split assignment and version references. Each specialist retains ownership of its labels, features, acquisition rules and release gates.

## Specialist manifest

Each specialist publishes one versioned JSON manifest alongside its corpus or model artifacts. Required manifest concepts:

| Field | Meaning |
| --- | --- |
| `manifest_version` | Version of this manifest structure |
| `specialist_id` | Stable machine identifier, e.g. `bass_character` |
| `display_name` | Human-readable specialist name |
| `lifecycle_state` | Current governed state; not a self-awarded deployment claim |
| `taxonomy` | Taxonomy ID, version and allowed labels |
| `features` | Feature schema and extractor versions; null before features exist |
| `corpus` | Dataset repository ID and observed visibility |
| `provenance_policy` | Accepted licences and provenance schema version |
| `split_policy` | Split strategy and grouping key |
| `artifacts` | Optional exact model/report references |
| `limitations` | Known gaps and restrictions |

The example at `examples/specialists/rhythm_percussion.manifest.example.json` is illustrative. It must not be read as a claim that the rhythm specialist has a trained model or has passed release gates.

## Shared record envelope

The JSON Schema at `schemas/psychic-record-envelope-v0.1.schema.json` defines the v0.1 envelope. Specialist-specific information belongs under `specialist_payload`; no shared feature names or universal labels are prescribed.

Required invariants:

1. `specialist_id`, taxonomy version and feature-schema version identify the semantics used to create a record.
2. Source page and track-level licence evidence are HTTPS URLs. Accepted licences are explicit; missing or uncertain evidence fails closed.
3. Artist identity and normalized artist-group key are retained for deduplication and artist-grouped splits.
4. Excerpt boundaries are reproducible and expressed in seconds.
5. `label.origin` distinguishes `human_gold` from `silver`. Silver is never promoted automatically.
6. A `human_gold` record includes reviewer ID, review timestamp and confidence. Silver records do not claim human reviewer evidence.
7. `indeterminate` is a valid human label where the specialist taxonomy defines it; its treatment in fitting and metrics remains specialist-governed. For the current bass and rhythm pilots it is retained for audit and excluded from classifier fitting/class metrics.
8. Split values are `train`, `validation`, or `test`; an artist-group key must not cross splits within a specialist dataset.
9. Features, when present, are derived data only. Raw audio, audio bytes, private audio URLs and credentials are prohibited.
10. A record is valid under this envelope only. Passing schema validation does not prove licence validity, reviewer independence, split isolation, scientific validity or deployability; those require separate validators and audits.

## Compatibility and adoption

- v0.1 is a target contract for new platform interfaces and newly emitted records.
- Do not bulk-rewrite historical bass records as part of this PR.
- A specialist adopts the envelope through an explicit adapter and a migration plan with round-trip tests.
- Specialist-specific schema changes require a version bump when meaning changes.
- Unknown specialist payload fields are preserved by the specialist adapter; shared tooling must not coerce one specialist's payload into another's schema.
- Any future orchestrator consumes a manifest only after checking lifecycle state and exact artifact/report references.

## Validation layers

Schema validation is necessary but insufficient. Before a record enters a learning corpus, the owning specialist must additionally verify:

- track-level licence evidence and attribution obligations;
- source identity, deduplication and artist normalization;
- reviewer identity and blinded review process for gold;
- no artist leakage across splits;
- no raw audio or secrets in the record or artifacts;
- taxonomy and feature versions match the owning specialist's manifest.

## Explicit non-goals

This contract does not start rhythm model training, change the existing bass trainer, change acquisition limits, create or expose credentials, merge specialist datasets, or connect Psychic to Resonate. Resonate remains out of scope; any future integration begins in read-only shadow mode.
