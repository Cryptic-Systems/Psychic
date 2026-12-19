# Scalable Acquisition Architecture

## Status

Architecture proposal for the next Psychic acquisition engineering stage. This document does not change model training, dataset labels, licensing policy, or Resonate integration.

## Why this is needed

The current Uncommon Ear acquisition path is a single long-running GitHub Actions job. The current implementation has several scale and reliability limits:

- The workflow input and script cap a run at 100 tracks.
- Catalogue discovery stops after 20 pages.
- Search and track-detail requests are sequential, with a fixed delay.
- HTTP 429 handling sleeps for the server-provided Retry-After value without an upper bound or a log message.
- Selected catalogue records and extracted feature records are held in memory during the run.
- Feature and metadata files are written at the end of acquisition, and Hugging Face archival happens only after the acquisition step succeeds.
- A runner timeout or cancellation can therefore discard work completed earlier in the run.

These are implementation constraints, not reasons to weaken source verification or quality controls.

## Target architecture

1. **Source adapters** — independent connectors for Uncommon Ear, FMA and future approved sources. Each adapter emits a common candidate/provenance envelope while preserving source-specific evidence.
2. **Discovery registry** — stable source IDs, canonical artist keys, audio hashes, source/run identifiers and explicit lifecycle states.
3. **Licence gate** — track-level evidence validation before audio download. Fail closed. Preserve the current approved licence allowlist and source-specific rules.
4. **Durable work queue** — candidates are split into bounded chunks. Every state transition is checkpointed to durable storage. A restarted worker resumes pending work and never repeats completed work unnecessarily.
5. **Independent workers** — discovery, metadata/licence verification, audio feature extraction and corpus bridging are separate jobs with explicit input/output contracts.
6. **Feature store** — immutable, versioned feature records with schema version, extractor version, audio SHA-256, provenance, artist split group and acquisition-run lineage.
7. **Research/review exports** — deterministic corpus snapshots and blinded review queues. Silver remains silver; human gold remains separate.
8. **Observability** — structured per-stage progress, throughput, retry counts, API latency, failure categories, checkpoint age and estimated remaining work.

## Storage strategy

### Initial implementation

Keep Hugging Face as the private durable artifact store. Store immutable, append-only run/chunk artifacts rather than rewriting one giant corpus on every track. Maintain a small run manifest that points to completed chunks and records their checksums.

GitHub Actions is the orchestrator and compute runner, not the source of truth. A runner's local disk is temporary.

### Later scale tier

If concurrent workers or write contention make repository-backed manifests unsuitable, move the mutable queue/lease state to a transactional database and large immutable artifacts to object storage. Keep the same record schemas and adapter interfaces so this is a storage-backend change, not a pipeline rewrite.

Do not add a database or paid cloud service until measured throughput, concurrency or manifest size requires it.

## Reliability requirements

- Every network request has connect/read timeouts.
- Retry only transient failures (429, selected 5xx, connection/timeouts); do not retry licence or schema rejection.
- Respect Retry-After but cap each sleep, log it, and use bounded exponential backoff with jitter.
- Set a finite retry budget; exhausted items go to a dead-letter/failure manifest.
- Persist discovery pages/cursors and per-track state so interrupted work can resume.
- Checkpoint after each small chunk and atomically publish a completed chunk manifest.
- Use idempotency keys based on source + canonical track ID, and verify audio hashes before accepting a feature record.
- Use workflow concurrency controls to prevent two runs from mutating the same acquisition ledger simultaneously.
- Apply explicit request-rate budgets per source; increase concurrency only when the source permits it.
- Keep raw audio transient. Delete it after extraction, including failure paths.
- Never allow incomplete or unverified provenance into the accepted feature store.

## Scaling model

Scale by increasing the number of bounded chunks and worker capacity, not by increasing one monolithic job's timeout.

Initial tuning should be conservative and measured:
- discovery page size and request rate are source-specific;
- extraction chunk size is configurable;
- worker concurrency defaults to one until API and runner behaviour are measured;
- checkpoint cadence is per completed chunk;
- retries and per-item failure handling are bounded.

A 50-track run and a 5,000-track campaign should use the same contracts and recovery mechanism. The latter should simply create more chunks and schedule more work.

## Metrics and run reports

Every run should report:
- candidates discovered, rejected and queued;
- licence pass/fail counts with reason codes;
- tracks completed, skipped as duplicates, failed and pending;
- request counts, 429s, retry counts, cumulative wait and latency percentiles;
- extraction duration and throughput;
- checkpoint/chunk identifiers and checksums;
- raw-audio cleanup status;
- artist leakage and duplicate-hash checks;
- exact source, code revision, extractor version and configuration.

Progress must be emitted before and after every potentially slow network operation, not only after a response returns.

## Delivery phases

### Phase A2b — resumable catalogue discovery

A controlled `test_interrupt_after_discovery_candidates` workflow input can deliberately terminate a run after a chosen number of candidate checkpoints. It is disabled by default. The drill uses the normal durable checkpoint path: record the failed run number, then dispatch a resume using that same checkpoint run number and confirm that already evaluated catalogue entries are not reprocessed.


The Uncommon Ear adapter now persists the current catalogue page payload, page offset, next cursor, selected verified candidates, diagnostics and discovery-complete state to the private Hugging Face checkpoint. The page is saved before detail lookups begin, and progress is checkpointed after each candidate is evaluated. A resumed run continues from the saved offset rather than restarting catalogue discovery. Extraction checkpoints remain independently resumable.

This remains a serialized, single-worker implementation. The catalogue page cap and acquisition cap are unchanged; this is recovery hardening, not a throughput increase. End-to-end interruption testing against the live source is still required before Phase A is considered complete.

### Phase A — make the current adapter safe to operate
- bounded retries, explicit request-start/request-end logs and structured error classes;
- persistent discovery cursor and per-track checkpoints;
- resumable extraction from pending items;
- chunk-level durable uploads and a run manifest;
- workflow concurrency guard and a cancellation-safe finalizer;
- tests for 429, timeout, retry exhaustion, interruption/resume, duplicate replay and partial archive recovery.

### Phase B — separate pipeline stages
- discovery/verification workflow produces durable candidate chunks;
- extraction workflow consumes verified chunks;
- bridge/review export consumes completed feature chunks;
- stage handoffs use immutable manifests and checksums.

### Phase C — controlled parallelism
- source-specific rate budgets and worker leases;
- configurable bounded concurrency;
- monitoring-based tuning and automatic pause on repeated source failures.

### Phase D — multi-source and larger-scale operations
- common source adapter contract;
- cross-source deduplication and provenance reconciliation;
- storage backend migration only when justified by measured scale.

## Non-negotiable research safeguards

- Only individually verified, explicitly approved licences may pass the gate.
- Raw audio is temporary and is never uploaded to Hugging Face.
- Artist-level split isolation and global deduplication remain enforced.
- Silver labels are never promoted automatically to gold.
- Human indeterminate labels remain preserved and excluded from bass-classifier fitting/metrics.
- Training remains gated by human gold counts and gold-only validation/test evaluation.
- Psychic remains disconnected from Resonate; any future integration is shadow-only until independently validated.
- No acquisition change may alter Resonate playback or EQ behaviour.

## Acceptance criteria for Phase A

Phase A is complete only when automated tests demonstrate that:
1. a 429 with a long Retry-After cannot block a worker indefinitely;
2. transient API failures exhaust a bounded retry budget and are reported;
3. interruption after any completed chunk can resume without losing or duplicating completed records;
4. repeated processing of the same candidate is idempotent;
5. partial uploads are not treated as completed chunks;
6. the workflow cannot run two writers against the same ledger concurrently;
7. accepted records retain complete licence/provenance evidence and raw audio is absent from published artifacts.
