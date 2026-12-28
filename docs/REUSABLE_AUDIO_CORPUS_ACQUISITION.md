# Reusable audio corpus acquisition

This pipeline is the shared ingestion layer for all Psychic specialists. It does **not**
assign specialist labels, extract specialist features, or train a model.

## One-time setup

Add GitHub Actions secret `HF_WRITE_TOKEN` with write access to the private Hugging
Face dataset repository. `HF_TOKEN` is accepted as a fallback only if it has write
access. Do not put tokens in manifests or repository files.

## Manifest contract

The manifest is a JSON array. Every row must contain:

- `id`: unique safe identifier
- `track_group_id`: grouping key to prevent related recordings crossing splits
- `url`: direct HTTPS audio URL
- `sha256`: expected SHA-256 digest
- `bytes`: exact expected byte count
- `license`: exactly `CC0-1.0` or `CC-BY-4.0`
- `source`: source catalogue name and record reference
- `attribution`: creator/title/source credit line (required even for CC0 for provenance)

Optional `split_group_id` can keep albums, creators or recording families together.
Optional human labels are stored as metadata only; acquisition never creates weak labels.
Every source record must be individually licensed for the intended commercial use.
No NC, ND, Sampling+, unclear, or unverified licence records are accepted.

## Dispatch

Run **Reusable licensed audio corpus acquisition** in Actions. Use `scope=shared`
for common source audio. This avoids duplicating the same audio for the four specialists.
Use a specialist identifier only for data that is genuinely specialist-exclusive.
Choose a new `run_id` for each batch; uploads are immutable run folders and can be
audited independently. Failed or interrupted downloads are not marked complete; rerun
the same manifest/run only after checking the existing remote run folder.

## Downstream specialist stages

The uploaded corpus is unlabelled source audio plus a checksum/licence lock. Each
specialist's own feature extractor and weak-supervision profile consumes the shared
corpus later. Bass labels therefore cannot leak into or constrain the other specialists.
Gold validation/test partitions remain separately governed by the training pipeline.

## Limits

Downloads are checksum- and byte-count-verified, bounded by `max_gib`, and cached
outside Git. The HF destination is created private. The manifest must be hosted at a
public HTTPS URL reachable by GitHub Actions; audio URLs must also be HTTPS.
