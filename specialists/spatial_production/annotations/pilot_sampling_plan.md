# Stage A — Pilot Sampling Plan

**Status:** Protocol aligned; candidate selection and rights clearance not yet completed  
**Specialist:** `spatial_production`  
**Pilot target:** 30 excerpts, approximately 20–30 seconds each

## 1. Objective

Select a small, varied set of legally cleared music excerpts that lets reviewers judge six independent spatial observations:

- Stereo width
- Depth
- Placement
- Movement
- Ambience
- Source separation

Sampling strata are curator-side coverage controls, not labels or mutually exclusive recording classes. An excerpt may exhibit several characteristics at once, including apparently conflicting ones (for example, wide but crowded).

## 2. Sampling allocation

| Curator-side stratum | Target | Coverage rationale |
|---|---:|---|
| Mono, dual-mono and narrow presentations | 5 | Test centered and constrained-width cases |
| Conventional stereo with clear lateral spread | 5 | Test moderate and wide presentations |
| Strong foreground/background layering | 5 | Test depth independently of width |
| Distinctly positioned sources | 5 | Test source localization and placement |
| Moving or evolving stereo scenes | 5 | Test stable, subtle and active movement |
| Dense, reverberant or deliberately contrasting mixes | 5 | Test ambience and separation, including mixed cases |
| **Total** | **30** | |

The curator must avoid selecting only obvious extremes. Include intermediate and ambiguous examples so that scale anchors can be challenged rather than merely confirmed.

## 3. Arrangement and production diversity

Use a variety of arrangements and production contexts, including where available:

- Acoustic ensembles and small groups
- Electronic and synthesized productions
- Vocal-led and instrumental recordings
- Sparse and dense arrangements
- Studio and live-room recordings
- Dry and reverberant presentations
- Stable and spatially evolving arrangements

These categories guide curator sampling only. They must not appear in reviewer materials or be used as annotation shortcuts. Do not balance or stratify reviewer-visible labels based on genre.

## 4. Excerpt selection controls

- Aim for 30 distinct recordings and, where practical, 30 distinct artists.
- Use excerpts long enough to establish musical context, generally 20–30 seconds.
- Preserve original stereo channel content. Do not downmix, widen, narrow, add reverb, denoise, compress, normalize, or otherwise spatially process the source.
- Avoid clips dominated by silence, speech, clipping or technical faults unless the fault is itself a deliberate research target.
- Keep the original sample rate and channel layout where feasible. Record any unavoidable decoding or playback conversion in curator-side technical notes.
- Record exact excerpt start and end times and a source-file checksum in the restricted curator manifest.
- Do not place raw audio in the repository, issue tracker, pull request, or Hugging Face dataset.

## 5. Rights and provenance gate

Preferred sources:
1. CC0 recordings with track-level evidence.
2. CC BY recordings with track-level evidence and a documented attribution plan.
3. Direct written permission from a rights holder explicitly covering the pilot's intended research and listening use.

Do not select recordings with unclear rights, download-only terms, or restrictive terms that conflict with the intended use. In particular, exclude non-commercial and no-derivatives material from this initial pilot unless the rights holder provides separate explicit permission that resolves the intended use.

A dataset's overall licence tag or repository card is not sufficient proof that every recording in it is cleared. Verify each selected recording individually.

For every candidate, curator-side rights evidence must include:
- Recording identifier and source URL
- Rights holder or uploader identity, as available
- Exact licence name and version, or written permission reference
- Evidence URL or archived evidence reference and date checked
- Attribution text and obligations, if applicable
- Confirmation that the intended pilot use is permitted
- Reviewer-facing random excerpt ID
- Excerpt boundaries and source checksum

Keep this mapping and rights evidence access-controlled and separate from blind reviewer materials. If rights cannot be verified, reject the candidate.

## 6. Blind annotation controls

Assign random IDs such as `SP-PILOT-001`. Reviewer-facing material may include only:
- Random excerpt ID
- Audio playback
- Excerpt duration
- Annotation form

Do not expose artist, title, genre, tags, source URL, curator notes, silver labels, other reviewers' annotations, or model predictions. Reviewers should not search for or identify the recordings.

## 7. Reviewer allocation

Required allocation:
- 30 unique excerpts.
- Three independent reviewers annotate every excerpt (90 primary annotations total).
- Each reviewer annotates all 30 excerpts, with excerpt order randomized independently.
- After at least seven days, each reviewer receives six repeated excerpts under new anonymous IDs (18 repeat annotations total).
- Repeats must not be adjacent to the original presentation and must not reveal that they are repeats.

All three independent annotations are retained for agreement analysis, not consensus-by-default. Preserve each original annotation before any adjudication discussion. Repeats are used only for intra-reviewer stability and remain linked through a restricted curator-side key.

## 8. Rights-safe data handling

Raw audio remains transient and is never uploaded to GitHub or Hugging Face. GitHub may contain the protocol, blank forms, non-sensitive aggregate reports and code later approved by the project owner. Do not commit the curator mapping, private permissions, personal data, or source audio.

No Hugging Face dataset repository or write credential is required for Stage A.

## 9. Exit criteria

Stage A sampling is ready for reviewer recruitment only when:
- The 30 candidate recordings have passed individual rights review.
- The six strata are represented without exposing them to reviewers.
- Excerpt boundaries and playback files have been checked.
- Blind random IDs and restricted curator mapping are prepared.
- Reviewer instructions and blank forms are frozen and versioned.

Stage B begins only after the owner confirms the actual pilot is ready and reviewers have been arranged.
