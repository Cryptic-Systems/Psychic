# Psychic Multi-Specialist Platform Architecture

**Status:** proposed platform foundation  
**Architecture version:** `psychic-specialist-platform-v0.1`  
**Scope:** shared contracts and orchestration for independently developed audio-character specialists.

## 1. Product direction

Psychic is a multi-specialist audio-character intelligence platform. It is not one monolithic classifier and it is not a genre classifier.

Each specialist owns its own:
- perceptual task and label taxonomy;
- source adapters and acquisition policy;
- provenance and licence validation;
- feature contract and extractor version;
- silver and human-gold corpora;
- artist-grouped splits, training, evaluation and model artifacts;
- release criteria and specialist card.

The platform provides shared infrastructure for identity, provenance, schema validation, artifact discovery, evaluation records, and inference orchestration. Shared infrastructure must not erase specialist-specific semantics.

## 2. Initial specialist registry

| Specialist ID | Domain | Initial state |
| --- | --- | --- |
| `bass_character` | Perceived bass character | Existing experimental specialist; not deployable |
| `rhythm_percussion` | Rhythmic and percussive character | Label pilot; no production model |
| `tonal_harmonic` | Tonal, melodic and harmonic character | Feature-validation research: Bark PSD descriptors and harmonicity proxies; no perceptual model or human-gold validation |
| `spatial_production` | Spatial and production character | Planned |

The registry is metadata, not a claim that a specialist is trained or available. Every specialist has an explicit lifecycle state: `proposed`, `taxonomy_pilot`, `data_pilot`, `feature_validation`, `training_experimental`, `validated`, `shadow`, or `retired`.

A specialist cannot skip gates by changing its lifecycle field manually. State transitions require recorded evidence and validation.

## 3. Specialist package contract

Every specialist must publish a versioned manifest containing:

- `specialist_id`, display name, purpose and non-goals;
- taxonomy name/version and allowed labels;
- feature schema/version and extractor version;
- corpus repository identifier and visibility;
- acquisition sources and licence policy;
- provenance schema version;
- split strategy and deduplication policy;
- training configuration and code revision;
- gold-only validation/test report references;
- model artifact reference, if one exists;
- lifecycle state, release decision and known limitations.

A specialist package is independently versioned. A change to labels or feature meaning requires a version change; it must not silently reinterpret old records.

## 4. Shared record envelope

Specialist-specific payloads live inside a common envelope. The envelope is deliberately small and does not prescribe the feature vector.

Required identity and provenance fields:
- `schema_version`
- `specialist_id`
- `taxonomy_version`
- `feature_schema_version` (when features exist)
- `record_id` and stable source/track identifier
- normalized artist identity and artist-group key
- source page URL and track-level licence evidence
- excerpt locator or reproducible analysis window
- label origin (`silver` or `human_gold`), reviewer evidence where applicable
- split assignment and deduplication keys
- extractor version and creation timestamp where applicable

The specialist payload contains its own primary label, optional observations and feature values. No universal feature vector is imposed. Unknown fields must not be silently coerced into another specialist's schema.

## 5. Isolation boundaries

- Each specialist has a separate dataset repository and specialist-specific paths.
- Raw audio is transient input only and is never uploaded to Psychic datasets or model artifacts.
- Silver and human-gold records remain distinguishable and auditable. Silver never becomes gold automatically.
- Human `indeterminate` records are retained for audit but excluded from classifier fitting and class-based metrics unless a future task explicitly defines otherwise.
- Artist identity is normalized consistently for deduplication and group splitting.
- A specialist may reuse a shared source adapter, but it must independently verify track-level licence and provenance before accepting a record.
- A specialist cannot write to another specialist's corpus or alter its taxonomy.

## 6. Common pipeline interfaces

The platform should define narrow interfaces rather than one giant workflow:

1. **Discovery adapter** — returns candidate identity and source metadata; it does not assign gold labels.
2. **Rights/provenance validator** — verifies approved licence evidence at track level and fails closed.
3. **Feature extractor** — consumes transient audio and emits only the specialist's versioned feature payload.
4. **Review queue builder** — creates blinded review tasks without exposing silver suggestions or model predictions.
5. **Gold importer** — validates human decision, reviewer evidence, taxonomy version and provenance.
6. **Dataset validator/splitter** — enforces schema, deduplication, artist grouping and split isolation.
7. **Trainer/evaluator** — uses human gold for validation/test; silver may be used only under explicitly documented confidence weighting.
8. **Artifact publisher** — stores versioned feature data, reports and model artifacts without raw audio.
9. **Inference adapter** — accepts the specialist's documented input contract and returns a typed prediction response.

Each stage must be idempotent, bounded in retries, observable, and resumable where long-running work is involved. Checkpoints must be durable and batched to respect storage-provider commit limits.

## 7. Training and release gates

- No model training from a taxonomy/usability pilot alone.
- Minimum five human-gold training examples per determinate class is a hard initial floor, not evidence of adequate generalization.
- Splits are artist-grouped; no artist may cross train/validation/test.
- Validation and test metrics are calculated on eligible human-gold records only.
- Report per-class support, precision, recall, F1, confusion matrix, macro-F1, accuracy, calibration/confidence behaviour and limitations.
- A specialist with tiny validation/test support remains experimental even if its headline score is high.
- A specialist is not deployable merely because a workflow succeeded or a model artifact exists.
- Any release decision must reference the exact corpus snapshot, code commit, feature schema, taxonomy and model artifact.

## 8. Orchestrator and combined response

The central orchestrator discovers specialists through the registry and invokes only specialists whose manifests and lifecycle state permit the requested mode.

A specialist response should include:
- specialist ID and model/version;
- taxonomy and feature schema versions;
- predicted label or ranked label distribution;
- confidence/calibration metadata where validated;
- evidence/quality flags;
- abstention or unavailable reason;
- corpus and evaluation report references.

The orchestrator must preserve each specialist's output as a separate, attributable result. It may provide a higher-level summary, but must not invent a cross-specialist score or collapse incompatible labels into one class. Missing, low-confidence or out-of-domain specialist output must remain explicitly unavailable/uncertain.

## 9. Resonate boundary

Psychic remains independent during research and validation. Any eventual Resonate integration begins in read-only shadow mode: Resonate supplies permitted feature frames, Psychic returns specialist predictions and diagnostics, and no Psychic output changes playback, EQ, routing or user controls.

Promotion beyond shadow mode requires a separate review and explicit approval. No specialist may directly control audio processing.

## 10. Contributor and compute model

Contributors may own or maintain individual specialists, review data, and propose training runs under a common contract. Access is least-privilege:
- read access to shared platform code where appropriate;
- write access only to the specialist repositories and workflows they maintain;
- no shared personal tokens;
- secrets stored in GitHub Actions or the relevant provider's secret manager, never in source files, notebooks or chat.

Separate Hugging Face accounts do not create extra compute entitlement and must not be used to evade rate limits or quotas. Compute allocation is explicit and measured per provider/account. GitHub Actions may orchestrate work, while durable datasets and artifacts remain in their designated repositories.

## 11. Initial implementation sequence

1. Land this architecture as documentation and agree on the package/manifest contract.
2. Complete the rhythm/percussion taxonomy pilot and revise its taxonomy if listening reveals ambiguity.
3. Define and test a rhythm-specific feature schema independently of the bass feature vector.
4. For Tonal, validate the existing Bark PSD descriptors and harmonicity estimator across FFT sizes, windows, sample rates, stereo channel configurations, and adversarial/inadequate-support cases. Keep these as DSP proxies, not perceptual labels.
5. Add a specialist-specific Tonal evidence contract with extractor/PSD provenance, frame timing, support and abstention tests.
6. Use rights-cleared, representative audio and blinded human-gold judgments before making perceptual Tonal claims or training a classifier.
7. Use the existing `Cryptic-Systems/psychic-rhythm-percussion-training` dataset repository for the Rhythm pilot; record its actual visibility and apply least-privilege workflow access.
8. Build small, resumable pilots from approved sources; validate annotation export, provenance, feature reproducibility and artist isolation.
9. Only then consider larger corpora and experimental training.
10. Implement registry and orchestrator against validated specialist manifests; keep inference disconnected from Resonate.

## 12. Non-goals for this phase

- No bulk acquisition.
- No model training or claims of deployability for the rhythm/percussion specialist.
- No raw-audio storage.
- No cross-specialist label blending.
- No Resonate playback or EQ control.
- No use of additional accounts to bypass provider quotas.
