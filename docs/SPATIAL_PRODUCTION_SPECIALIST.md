# Spatial and Production Specialist — Charter

**Status:** proposed taxonomy pilot; no trained model  
**Specialist ID:** spatial_production  
**Initial contract target:** psychic-record-envelope-v0.1

## Mission

Describe the perceived spatial presentation of a recording: how sources occupy, move through, and relate within the stereo or multichannel field, including width, depth, placement, ambience and separation.

This specialist is not a genre classifier, source separator, room-acoustics measurement system, mixing-quality judge, or automatic mastering assistant. It must describe audible evidence, not infer the production tools or intentions that created it.

## Ownership

**Proposed specialist lead:** Pr-Reeves

The lead may propose the spatial taxonomy, listening protocol, specialist-specific feature research and evaluation plan. Changes to shared contracts, corpus policy, security, or other specialists remain subject to platform maintainer review. Ownership does not grant repository write access or dataset credentials automatically.

## Research questions

The first pilot should establish whether reviewers can reliably distinguish perceived stereo width versus focused/centered presentation; foreground/background depth and layer separation; stable placement versus audible movement; ambience/space versus dry, close presentation; and coherent spatial organization versus diffuse or crowded placement.

These are observation dimensions, not yet mutually exclusive primary classes. Do not freeze a classifier taxonomy until the listening pilot demonstrates that the concepts are separable and repeatable.

## Proposed pilot protocol

1. Select a small, diverse set of legally cleared excerpts with varied arrangements and spatial presentations.
2. Blind reviewers to genre, artist, title, tags, silver labels and model output.
3. Listen once for overall impression, then again for width, depth, placement, movement, ambience and source separation.
4. Record separate ordinal observations (for example low / medium / high / unclear) rather than forcing one label prematurely.
5. Add a short evidence note tied to audible cues; mark unclear dimensions rather than guessing.
6. Have a second reviewer independently annotate a shared subset when available. Measure agreement by dimension and review disagreements before changing definitions.
7. Decide whether the task should remain multi-dimensional or whether evidence supports one or more carefully defined classification heads. Version any taxonomy change.

## Guardrails

- Do not infer stereo width from genre, instrument list, era, artist or metadata.
- Do not equate loudness, brightness, reverb amount or production polish with spatial width.
- Distinguish perceived width from mono compatibility and phase coherence; do not make technical claims without measurements.
- Distinguish perceived depth from simple level differences; use multiple audible cues and allow uncertainty.
- Do not infer exact panning, room size, microphone technique, plugin, production chain or recording venue from listening alone.
- Avoid a single overall good/bad production score. Character description and quality judgement are different tasks.
- Preserve human indeterminate/unclear observations for audit. They must not be converted to determinate labels automatically.
- Keep human gold and silver separate; silver never satisfies gold gates or becomes gold automatically.
- Keep artist-grouped splits and verify track-level rights evidence.
- Raw audio is transient input only and must never be uploaded to Psychic datasets or artifacts.
- No Resonate playback, EQ, routing or control changes. Any future integration begins in read-only shadow mode.

## Candidate feature research (not yet approved)

After the taxonomy pilot, investigate features only when they map to validated perceptual dimensions. Candidate research areas include inter-channel level and time differences, mid/side energy relationships, stereo correlation, frequency-dependent width, direct-to-reverberant proxies, onset coherence between channels, and time-varying spatial statistics.

Every feature needs a precise definition, deterministic extractor, version, test fixtures and known failure modes. Features must not be treated as ground truth labels. Mono sources, lossy codecs, mastering, phase processing and arrangement density can confound measurements.

## Entry gates before implementation

The specialist is ready to move beyond taxonomy pilot only when annotation dimensions have written operational definitions and counterexamples; reviewers can apply them consistently to a shared subset; ambiguous or unobservable dimensions can be marked clearly; a versioned record format preserves reviewer evidence and provenance; proposed features map to specific validated dimensions and have tests; and a separate specialist dataset location and access policy are confirmed.

Training requires a separate later decision: minimum five human-gold training examples per determinate class (only a floor), artist-grouped splits, and gold-only validation/test metrics with adequate support. A successful CI run or a small pilot is not evidence of deployability.

## First deliverables

1. Short listening pilot proposal and sampling rationale.
2. Annotation sheet with dimension definitions, scale anchors and evidence-note guidance.
3. Pilot agreement summary and examples of disagreements.
4. Recommendation: retain multi-dimensional observations or propose a versioned taxonomy.
5. Only after approval, a spatial feature research proposal.

No bulk acquisition, feature extraction pipeline, training run, or Resonate integration is authorized by this charter.
