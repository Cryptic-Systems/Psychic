# Four-Specialist Cooperative Learning Roadmap

**Status:** approved research direction; implementation begins with contracts and independent specialist baselines  
**Decision date:** 2026-12-22  
**Architecture scope:** Bass, Rhythm, Tonal, Spatial  
**Current implementation boundary:** research branch only; no Resonate integration or production behavior changes

## 1. Decision

Psychic will develop Bass, Rhythm, Tonal and Spatial as one coordinated audio-intelligence system, rather than treating them as four permanently isolated projects.

The system will have:
- a shared, versioned audio-measurement and evidence foundation;
- four independently accountable specialists with their own tasks, labels, features, models and validation;
- a cross-specialist evidence layer that can compare, challenge and contextualize specialist outputs;
- a cooperative learning and orchestration layer, introduced only after independent baselines exist.

This is **not** approval to train one undifferentiated model immediately. The initial learning strategy is independent baselines plus shared scene data and shared low-level measurements. Shared-representation/multi-task training and cooperative learning are later controlled experiments.

## 2. Why change direction now

Spatial experiments show that its current audio-derived movement proxies are confounded by source character, level, width, envelopes and mixtures. Adding more regressors or simple condition interactions did not reliably resolve those failures.

The other specialists can provide complementary observations:
- Bass: low-frequency energy, harmonic structure, bass transients and their temporal behaviour.
- Rhythm: onset timing, transient density, periodicity, repetition and rhythmic regularity.
- Tonal: pitch/harmonic structure, spectral continuity, tonal stability and frequency trajectories.
- Spatial: inter-channel and time-frequency spatial evidence, movement/width/position proxies, support and ambiguity.

These observations may help distinguish a true spatial change from changes in musical content or signal activity. They are candidate evidence, not guaranteed solutions. No cross-specialist output is ground truth for another specialist.

## 3. Target architecture

```text
                 Shared audio evidence foundation
       (frames, spectra, onsets, energy, quality, provenance)
                              |
             +----------------+----------------+
             |                |                |
           Bass             Rhythm           Tonal           Spatial
        specialist        specialist       specialist      specialist
             |                |                |                |
             +----------------+----------------+----------------+
                              |
                 Cross-specialist evidence layer
          (typed evidence, confidence, support, disagreement)
                              |
                  Psychic cooperative intelligence
          (hypotheses, validation, abstention, rollback)
```

The foundation shares measurements and metadata, not an assumed universal perceptual feature vector. Each specialist remains responsible for interpreting those measurements for its own task.

## 4. Development and training sequence

### Phase A — Shared contracts and inventory (start now)
1. Record the four-specialist architecture and decision.
2. Inventory existing code, datasets, feature schemas, labels, workflows and evaluation status for each specialist.
3. Define a minimal common evidence envelope: specialist identity/version, frame/time range, typed evidence name/value/unit, validity/support, confidence semantics, provenance and abstention reason.
4. Keep specialist-specific payloads namespaced and versioned. Missing or invalid evidence must remain missing/invalid, never silently become zero.
5. Build contract tests before any cross-specialist consumer.

### Phase B — Complete independent foundations in parallel
- Preserve existing Bass work and its labels, features, model and validation.
- Continue Spatial's controlled counterfactual research and honest abstention; do not pause it while the other specialists are built.
- Bring Rhythm to a reproducible synthetic/measurement baseline, then its own reviewed-data path when appropriate.
- Bring Tonal to a reproducible feature and synthetic-validation baseline, respecting the existing psychoacoustic tonality design's diagnostic-only boundary.
- Use shared procedural scenes where possible, with specialist-specific construction truth. Synthetic truth is not human perceptual Gold.
- Each specialist must publish an independent baseline and failure analysis before its predictions can influence another specialist.

### Phase C — Shared-representation experiments
Compare:
1. independent specialist models;
2. shared low-level representation with specialist-specific heads;
3. carefully selected shared latent layers or auxiliary objectives.

Use identical scene identities, split assignments and held-out conditions for fair comparison. Evaluate each specialist separately, including per-condition and low-support results. Shared training is accepted only if it improves relevant held-out performance without materially damaging another specialist. Aggregate scores cannot hide specialist regressions.

### Phase D — Cooperative evidence and learning
1. Specialists exchange typed observations and uncertainty, not unqualified hard labels.
2. Consumers test whether each evidence source adds value using matched ablations.
3. Include missing, corrupted, contradictory and out-of-domain evidence tests.
4. A challenger may propose a correction or new feature relationship; it cannot promote itself.
5. Promotion requires held-out improvement, subgroup checks, independent seed replication and a rollback path.
6. Keep stable reference models beside adaptive challengers. Do not allow self-generated pseudo-labels to become Gold.

## 5. Spatial-specific hypotheses to test

Cross-specialist evidence may help Spatial diagnose:
- rhythmic/onset changes that explain apparent broadband energy or ILD changes;
- stable harmonic tracks versus changing spectral content;
- low-frequency source activity that differs from high-frequency activity;
- whether a spatial cue is supported across frequency bands and time;
- whether disagreement between specialists indicates mixture ambiguity or insufficient evidence.

For every hypothesis, compare Spatial alone against Spatial plus one evidence source, and then combinations. Use matched scenes where only one factor changes (movement, envelope, source recipe, relative level, width, source count or rhythmic/tonal structure). Include adversarial cases where the additional specialist is wrong or unavailable.

No specialist is allowed to veto Spatial solely because its own confidence is high. Cross-specialist agreement is not proof of correctness.

## 6. Evaluation and promotion rules

- Keep existing specialist baselines frozen as comparators.
- Use independent scene/seed sets and held-out combinations; do not split paired counterfactual variants across train and test.
- Report per-specialist metrics, per-condition metrics, support, calibration where established, abstention coverage and error severity.
- Compare against specialist-only baselines and simple measurement-only baselines.
- Require replication across independent seeds.
- Treat synthetic renderer-setting recovery as synthetic construction recovery only.
- Require human-reviewed Gold before making human-perception claims.
- Reject changes that improve average scores while creating severe subgroup regressions or reducing appropriate abstention.
- Record exact code revision, schema versions, data snapshot, seeds and workflow result for every promotion decision.

## 7. Safety, provenance and runtime constraints

- No raw audio, generated WAVs, stems or proprietary/commercial recordings in GitHub artifacts or committed datasets; synthetic audio is ephemeral.
- Preserve Gold, Silver, synthetic construction truth and DSP proxies as distinct provenance classes.
- No automatic promotion of Silver or model-generated labels to Gold.
- No unreviewed production dependencies or license changes.
- Shared measurements must not compromise real-time callback constraints. Any expensive analysis belongs on a worker path; callback work remains bounded, non-blocking and allocation-free.
- Cross-specialist inference is diagnostic/research-only until separately validated.
- No Resonate playback, EQ, routing, safety-limit or user-setting changes are authorized by this roadmap.
- Preserve uncertainty and abstention. The design principle is **self-correcting, not self-confident**.

## 8. Explicit non-goals for the first implementation

- No monolithic model trained across all labels.
- No forced common label taxonomy or common specialist feature vector.
- No cross-specialist hard-label pseudo-labelling.
- No automatic spatial movement threshold or estimator promotion.
- No claim that multi-specialist agreement establishes human perceptual truth.
- No production integration.

## 9. Immediate engineering milestones

1. Complete and document the current Spatial magnitude-aware correlation audit; keep it research-only.
2. Inventory the actual Bass, Rhythm, Tonal and Spatial implementation states.
3. Add a minimal, versioned cross-specialist evidence contract and unit tests.
4. Add a shared synthetic scene manifest/identity convention so specialist experiments can use matched scenes without sharing target semantics.
5. Implement Rhythm and Tonal baselines against their own objectives.
6. Build the first matched Spatial ablation using one validated Rhythm or Tonal evidence source.
7. Only then start shared-representation training.

## 10. Success criterion

Psychic succeeds at this architectural transition when each specialist remains independently measurable, while controlled cross-specialist evidence or shared learning produces reproducible held-out improvements that no specialist could obtain alone—without hiding uncertainty, degrading another specialist, or weakening provenance.
