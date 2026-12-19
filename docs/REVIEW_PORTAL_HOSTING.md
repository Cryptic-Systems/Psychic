# Publishing the Psychic review portal

The browser-only review portal lives in
`tools/model_training/review_portal/index.html`. This workflow publishes only
that static HTML file to GitHub Pages. It does **not** publish the training
dataset, review queue, completed annotations, model artifacts, or audio.

## First-time setup

1. Open the Psychic repository's **Settings → Pages**.
2. Under **Build and deployment**, select **GitHub Actions** as the source.
3. Save the setting.
4. Open **Actions → Publish Psychic review portal → Run workflow** and run it
   against `main`.

After a successful deployment, GitHub Actions reports the public Pages URL.
The URL is also shown in the workflow's deployment environment.

## Updating the portal

Changes to files under `tools/model_training/review_portal/` on `main`
automatically trigger a new deployment. The workflow can also be run manually.

## Privacy and review procedure

The page is static and runs in the reviewer's browser. The reviewer chooses
the queue JSONL file from the private dataset repository after downloading it.
The portal reads that file locally and exports a completed JSONL file locally.
It does not fetch the queue, send labels, upload audio, or call a backend.

If an original FMA listening URL returns a not-found page, use the portal's
alternate `/index.php/music/...` link or its FMA title-and-artist search link.
Verify the license displayed on the current track page before labeling; if it
does not match the queue's approved CC BY 4.0 / CC0 declaration, leave the
record pending and flag it for dataset-license review.

Keep the dataset repository private. Do not place queue files, review exports,
tokens, audio, or reviewer identity details in the public Psychic repository.
Use an opaque reviewer ID. Upload completed review JSONL only to the private
dataset repository, then run the audited merge tool against the licensed source
export. Never treat model predictions or silver labels as human gold labels.

GitHub Pages hosting is public. Anyone with the URL can open the tool, but
without the private queue they cannot access the pilot records.
