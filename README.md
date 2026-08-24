# Resource-Aware Edge AI for Maize Disease Recognition

This repository implements a reproducible study of lightweight maize-disease classifiers under
controlled-to-field domain shift and edge-device constraints. The primary benchmark trains on
PlantVillage and evaluates on a separately controlled PlantVillage test set and locked PlantDoc
field-domain data.

The primary scientific question is not simply which model has the highest clean-dataset accuracy:

> Can a compact model retain useful maize-disease recognition after leaving the controlled domain
> while meeting realistic latency, memory, storage, and energy constraints?

## Milestone 1

Milestone 1 establishes the defensible data and experiment foundation:

- official-source acquisition with commit provenance;
- maize-class inventory and formal label-mapping status;
- exact and perceptual duplicate discovery;
- PlantVillage leaf-aware and PlantDoc parent-aware split groups;
- deterministic contact sheets and dataset statistics;
- draft manifests that cannot be called frozen while blocking audit issues remain;
- a reproducible MobileNetV3-Small training and cross-domain evaluation command;
- experiment metadata tied to the data-manifest hash and source revision.

## Quick start

```bash
python -m pip install -e '.[dev]'
maize-edge acquire all
maize-edge audit --config configs/datasets.toml
maize-edge duplicates --manifest data/manifests/raw_inventory.csv
maize-edge contact-sheets --manifest data/manifests/audited_inventory.csv
maize-edge duplicate-sheets
maize-edge split --manifest data/manifests/audited_inventory.csv --draft
maize-edge validate --manifest data/manifests/audited_inventory.csv \
  --split-dir data/splits/draft
```

Training dependencies are optional because dataset auditing should work without PyTorch:

```bash
python -m pip install -e '.[train]'
maize-edge train --config configs/mobilenet_v3_small.toml
```

Full procedures and test-use rules are documented in [data/README.md](data/README.md) and
[docs/study_design.md](docs/study_design.md). The first executed audit is summarized in
[docs/dataset_audit.md](docs/dataset_audit.md).

The verified software stack is recorded in [docs/environment.md](docs/environment.md), while
decisions that require researcher identity or domain expertise are listed in
[docs/project_decisions.md](docs/project_decisions.md).

The exact verified CPU environment can be reproduced with:

```bash
python -m pip install -r requirements.lock
python -m pip install -e . --no-deps
```

## Scientific guardrails

- Never tune on `pd_final_test`.
- Never split photographs of the same leaf or parent image across partitions.
- Never accept `Corn leaf blight == Northern Leaf Blight` from filename similarity alone.
- Never compare four-class PlantVillage F1 with three-class PlantDoc F1 as a domain delta.
- Never describe the three-disease closed-set benchmark as an operational disease detector.
- Never report an edge-efficiency claim without measurements on the target hardware.

Original image datasets are excluded from Git. Only acquisition code, checksums, provenance,
manifests, exclusions, and permitted derived summaries belong in the repository.

## Agronomist reviewer app

The local Astro application in [`reviewer/`](reviewer/) turns the audit manifests into an expert
review workspace. It provides:

- focused review of all 376 PlantDoc crops using the exact `apply-reviews` decision vocabulary;
- side-by-side adjudication of all 18 exact and perceptual duplicate candidates;
- filterable inspection of the complete 4,228-image audited inventory;
- protocol and freeze-gate guidance inside the review workflow;
- browser-local autosave, CSV import, and schema-compatible CSV export.

Raw images are read from `data/raw/` through validated local endpoints. They are not copied into the
app or included in its Git history.

```bash
cd reviewer
npm install
npm run dev
```

Open `http://localhost:4321`. See [`reviewer/README.md`](reviewer/README.md) for reviewer handoff,
production-build, and CSV application instructions.
