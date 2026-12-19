# Psychic audio data acquisition

## Stage 13 scope

The acquisition pipeline downloads checksum-pinned audio from a user-approved
manifest. It does not scrape streaming services, bypass access controls, infer
copyright permissions, fabricate bass-character labels, or put raw audio in
Git. Every asset must carry source, attribution, a stable track-group ID, exact
byte count, SHA-256, and an explicit license identifier.

The downloader currently permits only **CC0-1.0** and **CC-BY-4.0**. It rejects
NonCommercial, NoDerivatives, Sampling+, ShareAlike, and unknown license
identifiers. This is a deliberately conservative commercial-use allowlist;
legal review is still required for the intended product and jurisdiction.
Attribution is retained in `manifest.lock.jsonl`.

## Manifest

Provide a JSON array. Example (the checksum and URL below are illustrative,
not a real downloadable recording):

```json
[
  {
    "id": "opaque-track-0001",
    "track_group_id": "opaque-source-track-0001",
    "url": "https://dataset.example.org/audio/track.wav",
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
    "bytes": 123456,
    "license": "CC-BY-4.0",
    "source": "Dataset name and release",
    "attribution": "Creator name and required attribution",
    "bass_character": "deep_sub_dominant",
    "labeler": "reviewer-id",
    "label_confidence": 0.95
  }
]
```

Labels are optional at acquisition time. If a bass-character label is supplied,
a human labeler is mandatory. The five accepted labels are defined by
`tools/model_training/validate_dataset.py`; uncertain samples should remain
unlabelled/indeterminate until reviewed. Audio acquisition alone does not
produce Psychic's 19-value feature vectors. A separate, version-matched
analysis/export pass must produce those features and human-reviewed labels
before `train_baseline.py` can run.

## Run locally

```sh
python tools/model_training/fetch_audio_resources.py manifest.json \
  --output /mnt/psychic-audio-cache --max-gib 100
```

The tool streams downloads, enforces the total/per-file size budget, verifies
exact byte count and SHA-256, writes atomically, and refuses to overwrite a
corrupt cache entry. Raw audio stays in the cache directory, not the repository.

## GitHub Actions and large datasets

Use the manual **Acquire licensed audio resources** workflow. A GitHub-hosted
runner is suitable only for a small bounded sample. For a large corpus, attach
a self-hosted runner with persistent, encrypted disk and sufficient free space;
select the `self-hosted` runner option. The workflow stores audio on that
runner and uploads only the small provenance lock file as an Actions artifact.
Do not upload a multi-gigabyte corpus as a workflow artifact or use Git LFS as
the dataset warehouse. For team-scale training, keep audio in access-controlled
object storage or a dataset hub and pass a manifest URL; use repository secrets
for private credentials, never embed tokens in manifests or logs.

The workflow accepts a public HTTPS manifest URL. It checks out no audio data
and does not run on every push. The downloader currently supports direct HTTPS
file URLs with pinned SHA-256; archive extraction and provider-specific API
authentication are intentionally not implicit.

## Dataset choice and label suitability

Dataset license and label suitability are separate gates. For example, FSD50K
contains 51,197 labelled sound-event clips, but its clip-level licenses vary
and include NonCommercial and Sampling+ restrictions. It is useful for sound
event research, not a drop-in labelled full-track bass-character corpus.
Only individually verified CC0/CC-BY 4.0 material may enter this pipeline.
See the [FSD50K dataset documentation](https://fsannotator.upf.edu/fsd/release/FSD50K/)
and its [per-clip license notes](https://huggingface.co/datasets/sumin0223/FSD50k/blob/main/README.md).

## Training gates

We begin the first supervised bass-character training run only after the
approved corpus has enough independently sourced full tracks in all five
classes, human-reviewed labels, track-group-disjoint train/validation/test
splits, and provenance for every sample. The existing synthetic trainer tests
are pipeline checks, not training data and not evidence of accuracy. Evaluate
per-class precision/recall/F1, confusion matrix, calibration and abstention;
keep the held-out test set untouched until model selection is complete.
