# Uncommon Ear CC0 acquisition plan

Status: source integration preparation; no tracks are approved until individually checked.

## Source and selection policy

Use the Uncommon Ear catalog API as a discovery and provenance layer. The API requires an account API key; store it only as the GitHub Actions secret `UNCOMMON_EAR_API_KEY`. Never commit it, place it in a URL, or expose it in a browser.

Initial search scope:
- Music only (`kind=music`).
- Exact `license=cc0` filter.
- Prefer original full-track audio (`original_url`); preview URLs are for playback and are not substitutes for full training audio.
- Require each returned track's own license object/terms to identify CC0 1.0, plus a source page and stable catalog ID.
- Exclude CC BY, CC BY-NC, unknown, missing, contradictory, or merely collection-level licence claims.
- Do not assume an API search filter alone proves licence eligibility: validate each track lookup before download.

## Acquisition safeguards

1. Fetch search pages with bounded pagination and respect 429 / Retry-After.
2. Re-fetch each selected track by ID before acquisition.
3. Persist catalog ID, title, creator, source page, catalog page, exact license ID/version, terms, credit line, original URL host, and retrieval timestamp in the run report.
4. Require HTTPS and reject redirects to unexpected hosts; cap audio size and duration.
5. Download only in the ephemeral GitHub Actions runner. Never upload raw audio to the repository or feature dataset.
6. Compute SHA-256 over the original bytes; convert with ffmpeg; run Psychic's native 19-feature extractor.
7. Reject malformed audio, empty or non-finite feature vectors, and any vector not exactly 19 normalized values in [0,1].
8. Keep source IDs namespaced (for example `uncommon-ear:<id>`); never relabel them as FMA IDs.
9. Split by normalized creator identity to prevent artist leakage. Missing/ambiguous creator identity is quarantine-only.
10. Metadata-derived labels remain silver. Bass labels are emitted only by existing explicit bass-character rules; genre/mood/instrument metadata is not bass ground truth.
11. Keep gold human annotations and gold-only validation/test metrics separate. A successful workflow is not evidence of model quality.

## First batch acceptance gate

Start with a small batch (up to 12 tracks), then inspect the report before scaling. The batch is useful only if it yields:
- track-level CC0 evidence for every item;
- working original audio downloads;
- successful native feature extraction;
- unique IDs and SHA-256 digests;
- creator-grouped splits without leakage;
- no fabricated gold labels.

The API documentation currently describes `original_url` as nullable and `preview_url` as lower quality. Tracks without a usable original URL are not training candidates; they may be considered separately for a browser-only listening queue if playback is verified.

## References

- https://uncommonear.com/docs/api
- https://uncommonear.com/license
- https://uncommonear.com/sources
