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

Run **Reusable licensed audio corpus acquisition** in Actions. Choose `source_mode=fma_cc0` to discover FMA automatically, or `source_mode=manifest` to ingest a separately prepared checksum-pinned manifest. Use `scope=shared`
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

## FMA CC0 source adapter (first source)

Run **Reusable licensed audio corpus acquisition** in Actions with `source_mode=fma_cc0`. The adapter queries the
Hugging Face Dataset Viewer for the FMA collection
`benjamin-paine/free-music-archive-commercial-16khz-full`, filters the track-level
`license` ClassLabel to index `6` (CC0 1.0), requires an original Free Music Archive
track page, downloads each audio file once, computes exact bytes and SHA-256, and
writes a manifest for the shared uploader. The audio is cached locally before upload
so expiring Dataset Viewer audio URLs are not fetched a second time.

The first batch defaults to 250 tracks. There are 752 CC0 rows in the currently
indexed Dataset Viewer result, but not every row is guaranteed to have a usable
audio object or original FMA page; the run report is authoritative for how many
actually pass. Continue with later offsets only after inspecting the prior run's
manifest and counts. Do not treat the dataset's licence class as a specialist label.

The source adapter is generic: future compatible Hugging Face Audio datasets can
use `build_hf_audio_manifest.py` with their own dataset/config/split, filter, and
explicit row-value-to-SPDX mapping. Every source still needs individual track-level
commercial-use rights. It does not infer or loosen licensing from a repository-level
licence.


## Unlabelled feature extraction (Bass pilot)

After one or more shared acquisition batches are verified, run **Extract shared licensed audio features** from the same research branch. Supply comma-separated acquisition run IDs (for example `fma-cc0-batch-001,fma-cc0-batch-002`) and a new `output_run_id`. The workflow downloads only the requested private source batches, checks each audio checksum again, builds Psychic's native 19-feature extractor, and writes feature vectors plus provenance to the private Bass training dataset under `pilot/shared_audio_features/<output_run_id>/`. Raw audio remains in the separate private source-audio repository.

This is intentionally an **extraction-only** stage. It does not assign a bass class, treat the native DSP heuristic as independent evidence, or start model training. The current FMA CC0 source adapter provides creator/title/source provenance but not the explicit bass-character descriptions required for the second independent weak-label family. The next metadata-enrichment stage must add independently sourced track-level bass descriptions/tags (or another genuinely independent evidence family) before the consensus label model can accept silver examples. Single-family evidence must continue to abstain.
