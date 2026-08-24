# Maize Evidence Desk

Maize Evidence Desk is the local reviewer interface for Milestone 1. It is designed for
agronomists and plant-pathology reviewers who need to inspect the actual source images while
preserving the study's audit trail.

## Start the app

Prerequisites:

- the repository's original datasets under `../data/raw/`;
- Node.js 22.12 or newer;
- dependencies installed with `npm install`.

Development mode:

```bash
cd reviewer
npm install
npm run dev
```

Open <http://localhost:4321>. WSL normally exposes this address directly to the Windows browser.

Production-mode smoke test:

```bash
npm run build
npm run start
```

Set `HOST` or `PORT` when a different listen address is needed. Set `MAIZE_PROJECT_ROOT` only when
the reviewer package is moved away from the repository it reviews.

## Reviewer workflow

1. Read **Protocol** and acknowledge the scientific scope.
2. Open **Image review**, enter a reviewer identity or role, and complete image quality, disease
   label, and include/exclude decisions.
3. Open **Duplicates** and adjudicate every candidate, prioritizing the four cross-label conflicts.
4. Use **Data explorer** for broader source-domain and metadata checks.
5. Export both CSV files. Browser state is a convenience copy, not the research artifact.

Review decisions are saved in browser `localStorage` under `maize-evidence-review:v1`. Export
regularly and when changing browsers or machines. Importing a previously exported PlantDoc review
CSV resumes completed image decisions.

Keyboard shortcuts in Image review:

| Key | Action |
|---|---|
| `J` / `K` | Next / previous filtered image |
| `1` | Confirm proposed disease label |
| `2` | Relabel as Gray leaf spot |
| `3` | Relabel as Leaf blight |
| `4` | Relabel as Rust |
| `U` | Mark disease evidence uncertain |
| `X` | Exclude disease evidence |
| `S` | Save and continue |

## Apply an exported review

The image-review export has the same fields as
`data/manifests/plantdoc_review_queue.csv`. Inspect the diff before replacing the working queue:

```bash
cp ~/Downloads/plantdoc_review_queue_YYYY-MM-DD.csv \
  data/manifests/plantdoc_review_queue.csv
git diff -- data/manifests/plantdoc_review_queue.csv
maize-edge apply-reviews
maize-edge split --manifest data/manifests/reviewed_inventory.csv --draft
maize-edge validate --manifest data/manifests/reviewed_inventory.csv \
  --split-dir data/splits/draft
```

Duplicate decisions are exported separately because they require researcher reconciliation before
they can change image usability or disease labels. The app never writes research manifests itself.

## Data and security boundaries

- `/api/image/:image_id` serves only IDs present in `audited_inventory.csv` and only paths below
  `data/raw/`.
- Preview requests create local WebP files under `.cache/previews/`; the cache is ignored by Git.
- Original images, reviewer browser state, and generated builds are not committed.
- The app is intended for a trusted local or controlled research network. It does not implement
  accounts or authorization and should not be exposed to the public internet.
- Dataset licenses and redistribution terms still apply. Building the UI does not authorize
  publication of source images.

## Verified stack

- Astro 7.2.4
- `@astrojs/node` 11.1.4
- Sharp 0.35.3
- TypeScript 6.0.3
- Node.js 24.19.0

`npm run build` runs `astro check` before creating the standalone Node server.
