# Spatial & Production Specialist

**Specialist ID:** `spatial_production`  
**Lifecycle:** Pilot — Stage A approved; Stage B pending  
**Mission:** Describe the spatial character of recorded audio through six independent observations.

## Scope

This specialist owns listening research, annotation methodology, specialist-specific feature research, and eventual independent evaluation for:

1. Stereo width
2. Depth
3. Placement
4. Movement
5. Ambience
6. Source separation

These are independent observations. They must not be collapsed into a single spatial-quality score or assumed to be mutually exclusive.

The specialist does not own the shared Psychic platform, other specialists, or Resonate integration. No shared platform behavior is changed by this pilot.

## Current stage

Stage A — listening research and pilot design.

Approved pilot proposal:
- 30 excerpts, approximately 20–30 seconds each.
- Six curator-side sampling strata, five excerpts per stratum.
- Two independent reviewers.
- 12 excerpts double-annotated; remaining excerpts single-annotated.
- Four-point ordinal anchors per dimension, with independent `uncertain` and `not_observable` states.
- Blind annotation; reviewer-facing materials omit artist, title, genre, tags, silver labels, curator notes, and model predictions.
- Prefer CC0 and CC BY sources, with rights verified for every recording individually.

See:
- [Pilot sampling plan](annotations/pilot_sampling_plan.md)
- [Annotation guide](annotations/pilot_annotation_guide.md)
- [Reviewer sheet](annotations/pilot_review_sheet.md)

## Non-negotiable safeguards

- Raw audio is transient and must never be uploaded to GitHub or Hugging Face.
- Store source mappings and rights evidence separately from blind reviewer materials.
- A dataset-level licence tag is not proof of rights for each embedded recording.
- Do not infer spatial labels from genre, artist, metadata, or signal features.
- Features are measurements and proxies, never ground-truth labels.
- Preserve uncertainty and dimension-specific observability.
- Do not train a model or implement a feature extractor before annotation repeatability is reviewed.
- Do not modify shared Psychic platform code or integrate with Resonate during this pilot.

## Review gates

- **Stage A:** Approve listening protocol, sampling and annotation materials. Approved.
- **Stage B:** Collect independent annotations; report agreement separately per dimension; document ambiguity; recommend taxonomy/head structure.
- **Stage C onward:** Requires explicit review approval after Stage B. No later-stage implementation is authorized by Stage A approval alone.

## Status discipline

This workspace contains a research plan, not a trained or deployed specialist. No spatial model, extractor, validated dataset, or inference adapter is claimed to exist.
