# FMA commercially licensed pack: source audit

**Audit date:** 2026-12-30  
**Status:** full metadata audit complete; 24-page crosswalk pilot complete; expanded 100-page pilot queued; not approved for ingestion  
**Dataset:** `benjamin-paine/free-music-archive-commercial-16khz-full`  
**Dataset page:** https://huggingface.co/datasets/benjamin-paine/free-music-archive-commercial-16khz-full

## Why it is worth investigating

The public dataset card describes 8,802 full-length FMA recordings (about 531 hours, 10.5 GB) selected as commercially licensed samples. Its schema exposes an audio payload, title, artist, album title, original FMA URL, a per-record license class, and a separate copyright string. This is a potentially much larger audio source than the exhausted 594-row FMA Music Flamingo catalogue scan.

The dataset card lists per-record license classes:
- CC-BY 1.0, 2.0, 2.5, 3.0 and 4.0
- CC0 1.0
- CC-Sampling+ 1.0
- FMA Sound Recording Common Law
- Free Art License
- Public Domain Mark 1.0

The dataset-level `cc-by-4.0` tag describes the dataset card/metadata and must **not** be treated as the audio license. The audio license must be read from each record.

## Historical partial Dataset Viewer audit (superseded by the full-manifest result below)

The Dataset Viewer reports 8,802 rows in the split, but its statistics response is marked partial and currently covers 5,417 examples. Within that indexed subset, the per-record license frequencies are:

| Per-record class | Indexed rows |
|---|---:|
| CC-BY 4.0 | 2,120 |
| CC-BY 3.0 | 1,783 |
| CC0 1.0 | 752 |
| FMA Sound Recording Common Law | 397 |
| Public Domain Mark 1.0 | 196 |
| CC-BY 1.0 | 104 |
| CC-BY 2.0 | 33 |
| Free Art License | 16 |
| CC-Sampling+ 1.0 | 14 |
| CC-BY 2.5 | 2 |
| **Indexed total** | **5,417** |

A conservative query for the clearly commercial CC-BY/CC0 classes with an empty copyright field returned 4,733 candidate rows within that indexed subset:
- CC-BY 1.0: 104
- CC-BY 2.0: 32
- CC-BY 2.5: 2
- CC-BY 3.0: 1,761
- CC-BY 4.0: 2,083
- CC0 1.0: 751

These are preliminary Dataset Viewer counts, not a full-corpus audit. The Viewer marks the filtered results partial; do not extrapolate these counts to all 8,802 rows or claim 4,733 fully verified recordings.

## Data-quality issue discovered

The `license` class and `copyright` field can conflict. For example, some records have license class CC-BY 4.0 while the copyright field explicitly says CC BY-NC-SA 3.0 US. The indexed subset contains 37 CC-BY 4.0 records with a non-empty copyright field, including 16 explicit BY-NC-SA conflicts. Other non-empty copyright values look like rights-holder names rather than license statements, but they are ambiguous without source-level reconciliation.

Therefore:
1. Never trust the dataset-level license tag as an audio license.
2. Never ingest a row with a license/copyright contradiction.
3. For the first conservative importer, require a per-row CC-BY 1.0/2.0/2.5/3.0/4.0 or CC0 1.0 class **and** an empty copyright field; quarantine all non-empty copyright fields.
4. Preserve the exact class label, mapped license URI, copyright string, dataset revision, row index, artist, album, title, and original FMA URL.
5. Reconcile each candidate against original FMA metadata/track IDs where possible before split assignment. Artist/album grouping must prevent leakage.
6. Verify the full 8,802-row manifest before reporting final eligible counts. Dataset Viewer partial statistics are not sufficient.

## Ingestion constraints

The source audio is distributed in a 16 kHz representation. This is adequate for the current 20–500 Hz bounded bass measurements, but it is not a substitute for full-band 44.1/48 kHz audio and must be recorded as a source-quality stratum. Do not compare its high-frequency features as if they came from full-resolution masters.

The dataset provides artist and album fields but does not expose the descriptive bass-language metadata needed by Psychic's current independent metadata evidence family. These recordings can expand acoustic feature coverage and support blinded review, but they do not automatically create Bass silver labels. The existing two-independent-family rule and minimum class-support gates remain unchanged.

Some original FMA URLs are blank. Where no original page is available, retain the dataset repository and stable row index as provenance, but do not invent an original track page or track ID. A deterministic row key may be used only together with the pinned dataset revision.

## Decision

Proceed to build a separate, test-covered acquisition adapter only after it can:
- enumerate the complete source manifest, not just the currently indexed Viewer subset;
- apply the conservative per-record license/copyright gate;
- crosswalk source rows to stable FMA track/artist/album identities without guessing;
- download selected audio without retaining or publishing the raw files;
- write complete attribution and source provenance into Psychic's feature checkpoint;
- preserve existing artist/album split groups and avoid duplicate recordings.

Until those checks pass, this source is a promising lead, not an approved corpus addition. Do not weaken the existing FMA licence allowlist or treat the 4,733 preliminary candidates as verified eligible audio.

## Historical full-manifest access investigation (2026-12-31; Viewer route superseded)

The pinned repository tree at revision `4fad7a587e80adca671184bd017d1d6ae8ea9a1d` was enumerated directly. It contains only `.gitattributes`, `README.md`, and a `data/` directory with 13 Parquet shards. There are no CSV/JSON/JSONL metadata sidecars or smaller metadata-only files at this revision. The 13 Parquet files range from approximately 454 MB to 1.07 GB each (about 10.9 GB total stored shard size); each contains the audio column alongside the metadata columns.

The original Dataset Viewer enumeration route was abandoned after it failed at offset 3,200 with HTTP 422. The subsequent projected Parquet audit, documented below, supersedes that failed approach.

### Next technical path: projected Parquet metadata scan

The next implementation should read the pinned Parquet shards through HTTP range-capable storage and project only these columns: `title`, `url`, `artist`, `album_title`, `license`, and `copyright`. It must not request or materialize the `audio` column. The scan should verify the exact shard list and revision, sum row counts to 8,802, enumerate every row exactly once, preserve stable source row indices, and then reuse the existing conservative row classifier and duplicate-track checks.

Before replacing the Viewer path, add a small diagnostic that proves the storage client is actually issuing range reads and that selected-column reads do not transfer the audio column chunks. Record per-shard row counts and bytes transferred. If the selected metadata columns cannot be read efficiently and reproducibly with range requests, stop rather than silently download all audio-containing Parquet shards. No paid hosted compute should be started without explicit spending approval.

At this historical stage, no eligible-row count had been established. The later full-manifest result below supersedes this status.



## Verified projected audit result (2026-12-31; workflow run #7)

The corrected projected-Parquet audit completed successfully on commit
`8af2d88bf55bddae70836496ff9d7c2d781ab319`. All seven eligibility/provenance
unit tests passed, and all 13 pinned shards were read. The per-shard row counts
sum to exactly 8,802; every source row was enumerated once.

The verified metadata-only classification is:

| Result | Rows |
|---|---:|
| CC-BY 4.0 candidates | 4,171 |
| CC0 1.0 candidates | 1,169 |
| **Candidates passing current metadata gate** | **5,340** |
| Disallowed per-record licence | 2,616 |
| Non-empty copyright; rights reconciliation required | 125 |
| Missing/unrecognised original FMA URL | 721 |
| **Quarantined** | **3,462** |
| **Total** | **8,802** |

The earlier 4,733 estimate from the partial Viewer index and the earlier zero
candidate result from the HTTPS-only URL parser are superseded. The legacy FMA
`http://freemusicarchive.org/music/{artist}/{album}/{track}` form is now
recognised. Since that legacy path does not expose a canonical numeric FMA track
ID, the adapter creates a deterministic path-scoped identity hash; this is an
internal deduplication key, not proof of an authoritative FMA track ID.

The workflow artifact contains the candidate and quarantine manifests plus the
audit report. The candidate manifest SHA-256 is
`e5ee12c57feb68fcbfb6aab8b05fa0978a4e3e34b093eb7cf979bdb8cfad0f77`.
Independent local checks confirmed 5,340 candidate rows, 3,462 quarantine
rows, unique candidate row indices/identities/URLs, and a matching manifest
hash. The 5,340 are **metadata-screened candidates only**. They are not yet
approved for audio acquisition, do not have independently verified source-page
rights, and are not Bass labels or training examples.

The Parquet query projects exactly six metadata columns and never selects
`audio`; the run completed quickly across all shards. The report records that
HTTP range access is expected, but it does not contain a byte-level transport
trace. Therefore, do not claim independently measured network-byte proof that
no audio column chunks crossed the network. The defensible statement is that
the query did not select, decode, or write the audio column and used DuckDB's
remote Parquet reader. The workflow did not acquire audio or create labels.

## Next gate: source identity and rights crosswalk

Proceed with a metadata-only crosswalk for the 5,340 candidates before any
audio download. The next adapter must:

1. Fetch or inspect the original FMA page for each candidate URL in a bounded,
   retryable, cache-aware process; do not infer rights from the dataset card.
2. Verify that the page resolves to the same track and artist/album identity,
   record the canonical FMA track identity where available, and retain the
   original URL and pinned dataset row provenance.
3. Confirm the page's licence and rights information against the dataset row.
   Any missing, changed, conflicting, inaccessible, or ambiguous rights evidence
   remains quarantined; do not interpret a blank copyright string as legal
   clearance.
4. Deduplicate using canonical track identity where available, with the
   path-scoped legacy hash only as a fallback. Preserve artist-level grouping
   to prevent split leakage.
5. Produce a new manifest and report with per-reason counts, provenance,
   source-page evidence timestamps, and stable hashes. Do not overwrite the
   original 5,340-row audit manifest.
6. Keep audio acquisition, feature extraction, weak supervision, and Bass
   training as separate later gates. No raw audio should be downloaded until
   the crosswalk passes and the existing acquisition constraints are reviewed.

No licence allowlist expansion, paid compute, audio acquisition, label creation,
or merge is authorised by this audit result.

## Projected Parquet audit implementation (historical implementation notes; verified result follows)

A separate implementation now exists at `tools/model_training/audit_fma_commercial_pack_parquet.py`. It reads the 13 original Parquet shards at the exact pinned commit, not the Dataset Viewer converted-Parquet reference. DuckDB's HTTP filesystem reader is used with an explicit six-column projection (`title`, `url`, `artist`, `album_title`, `license`, `copyright`); the query deliberately does not select `audio` or use `SELECT *`. Stable source row indices are assigned in shard order and the script requires exactly 8,802 rows before producing candidate/quarantine manifests. The existing conservative classifier and duplicate-track checks are reused.

The audit workflow installs DuckDB and runs this projected reader after the unit tests, with a 45-minute limit. The implementation was subsequently verified by workflow run #7, with results and caveats recorded in the preceding verified-results section.

No audio is selected or decoded by the script; no audio acquisition, label creation, training, or licence-policy change is authorized by this step.


## Source-page crosswalk pilot result (2026-12-31; workflow run #8)

The first bounded, deterministic artist-diverse source-page pilot completed on
commit `f841b1abf22ef95cb925746a03a8c3724dea986f`. It probed 24 candidate
pages without downloading audio. Four crosswalk unit tests passed. The report
classified the outcomes as follows:

| Pilot outcome | Rows |
|---|---:|
| Page identity and expected licence markers matched; manual review still required | 13 |
| Source page returned a non-200 response | 7 |
| Expected licence marker not visible on the page | 3 |
| Track or artist identity not confirmed | 1 |
| **Total probed** | **24** |

A matching page is labelled `pilot_match_requires_review`, never cleared.
The pilot's 13 matches are metadata evidence only and do not establish legal
clearance or authorize audio acquisition. Non-200 pages, absent licence
markers, and identity mismatches remain quarantined. The pilot report hash is
`c5387fe62b0bb44697d0151ffcb2fbd556e79fc213f462e005d95dd17a91934c`.

The workflow has now been expanded to a deterministic 100-page artist-diverse
pilot, retaining the same strict page-host/HTTPS checks, response-size cap,
retry policy, identity/licence evidence capture, and review-only outcome.
This larger pilot is intended to estimate source-page availability and parser
coverage across a broader artist sample; it is not a full crosswalk of the
5,340 candidates and must not be used to extrapolate legal eligibility.

The 100-page pilot is triggered by the workflow update and must complete
before any decision about a full metadata crosswalk. Audio acquisition,
feature extraction, weak supervision, Bass training, licence-policy changes,
paid compute, and PR merge remain separate and unauthorized gates.


## Expanded source-page crosswalk pilot (2026-12-31; workflow run #9)

The 100-page artist-diverse pilot completed successfully on commit
`2e7f8d77eda5e015bac02be563ec1fcd0fbc3254`. The workflow's crosswalk
unit tests and full metadata audit both passed. The pilot report SHA-256 is
`d87192e8ab5ab0a745630d4a9a08dfc3d59620f80ae9d704cd1f05c772c52f6f`.

| Pilot outcome | Rows |
|---|---:|
| Page identity and expected licence markers matched; manual review still required | 63 |
| Source page returned a non-200 response | 25 |
| Expected licence marker not visible on the page | 10 |
| Track or artist identity not confirmed | 2 |
| **Total probed** | **100** |

The match rate is 63% for this deterministic artist-diverse pilot, but it is
not a legal-clearance rate. All 63 matching rows remain explicitly
`pilot_match_requires_review`; none is approved for audio acquisition. The
37 other rows remain quarantined. This pilot is a sample of the candidate
manifest, not a full crosswalk, and its rates must not be extrapolated as
candidate eligibility.

The next step is a larger bounded 500-page metadata-only pilot. It will retain
the existing strict host/HTTPS, response-size, retry, identity, and licence
evidence checks. Its purpose is to reveal whether the 100-page result is
stable across a larger artist-diverse sample and to identify recurring page
failure patterns. No audio acquisition, label creation, licence-policy
expansion, paid compute, or merge is authorized.
