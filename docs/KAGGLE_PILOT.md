# Run the Psychic FMA pilot on Kaggle

This notebook is designed to start the first real, human-labelled Psychic training-data pipeline without local compute.

## Notebook

Import this notebook into Kaggle from the Psychic GitHub branch:

- File: `notebooks/kaggle_fma_pilot.ipynb`
- Branch: `feature/stage-13-autonomous-intelligence-reliability`

Open Kaggle, create a new notebook, and use **File → Import Notebook** with the GitHub raw notebook URL:
`https://raw.githubusercontent.com/Cryptic-Systems/Psychic/feature/stage-13-autonomous-intelligence-reliability/notebooks/kaggle_fma_pilot.ipynb`

In notebook settings:
1. Enable Internet.
2. CPU is sufficient; GPU is not required.
3. Add the `HF_TOKEN` write token under Kaggle Notebook Secrets before running the notebook.
4. Execute the setup, license-scan and extraction code cells first. Do **not** rely on a single unattended **Run All** pass for annotation: the final upload cell is intentionally gated until human labels exist.
5. Use the rendered blind-listening controls to label samples and press **Save annotation** for each one. Each save is checkpointed immediately.
6. After annotating, run the final validation/upload cell. You can stop and resume between annotations; feature vectors and saved labels are restored from Hugging Face.

## Hugging Face write token

Create a Hugging Face access token with **write** permission for your account. In Kaggle, open the notebook's **Add-ons → Secrets** (or Secrets panel), add a secret named `HF_TOKEN`, and paste the token there. Do not put the token in notebook source or commit it to GitHub.

The notebook uses the `HF_TOKEN` secret for resumable checkpoints in the private dataset repository. It stores extracted feature vectors and provenance at `pilot/checkpoints/fma_features_v1.json`, then saves each annotation at `pilot/checkpoints/fma_annotations_v1.json` as soon as the Save annotation button is pressed. On a later Kaggle session, it restores those records, re-downloads audio temporarily for listening, and verifies the audio hash before reusing stored features. Checkpoints never contain raw audio, signed audio URLs, or the Hugging Face token. If the secret is absent or cloud sync fails, local checkpoints are retained in the Kaggle working directory; add the secret and rerun to sync. Kaggle session-local files can still be lost if the session is discarded before a successful cloud sync. The notebook also uploads the final validated labelled 19-feature JSONL to the private dataset repository:


`https://huggingface.co/datasets/innotrepid/psychic-bass-character-training`

It does not upload raw audio.

## Pilot source and license filter

The pilot queries the 594-record FMA-derived collection `atoof/fma-music-descriptions`. Its top-level dataset card says CC BY 4.0, but individual attribution records contain mixed licenses. The notebook therefore parses each track's attribution and accepts only the exact Creative Commons Attribution 4.0 URL. It excludes BY-NC, BY-ND, unknown and malformed licenses. Do not weaken this filter to increase the sample count.

The pilot downloads at most 40 approved tracks into the temporary Kaggle session, computes Psychic-native features, and offers blind manual annotation. It deliberately hides titles, artist, tags, descriptions and heuristic predictions while listening.

## Annotation

Listen to the full recording where practical. Choose one of the five bass-character classes, record confidence and optional rationale. Use `indeterminate` if the evidence is weak. Do not infer a label from metadata or the heuristic.

A second independent annotation and adjudication are required before a production corpus. The first pilot is not necessarily large or balanced enough to train. The notebook reports class counts and runs Psychic's dataset validator before uploading.

## Privacy and storage

- Do not share or commit Kaggle/Hugging Face tokens.
- Raw audio remains in the temporary Kaggle session and is not uploaded to Hugging Face.
- Only approved, manually labelled features and required provenance are uploaded.
- Keep the Hugging Face dataset repository private.
