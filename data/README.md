# Dataset protocol

Original images live under `data/raw/` and are ignored by Git. The acquisition command clones only
official project repositories and records the exact source revision under `data/manifests/provenance/`.

## Required sources

| Local name | Official source | Role |
|---|---|---|
| `plantvillage` | `spMohanty/PlantVillage-Dataset` | Controlled source domain and official leaf grouping |
| `plantdoc-cropped` | `pratikkayal/PlantDoc-Dataset` | Cropped field-like classification images |
| `plantdoc-detection` | `pratikkayal/PlantDoc-Object-Detection-Dataset` | Parent images and annotations used to verify crop lineage |

Do not substitute merged Kaggle derivatives.

## Artifact lifecycle

1. `raw_inventory.csv` records every configured maize image without modifying the source.
2. `audited_inventory.csv` adds exact and perceptual duplicate groups.
3. `duplicate_candidates.csv` requires human review, especially for cross-label pairs.
4. Contact sheets support class and quality review. Every PlantDoc maize image should be reviewed.
5. Edit `plantdoc_review_queue.csv` and `label_mapping.csv`, then run `maize-edge apply-reviews`.
6. `data/splits/draft/` may be regenerated and is not valid for confirmatory training.
7. `data/splits/frozen/` is created only after label reconciliation, duplicate review, parent-lineage
   verification, and the split validation report all pass.

## Review fields

`mapping_status`, `review_status`, `usable`, `exclusion_reason`, and `notes` must retain the reason
for every inclusion or exclusion. Do not delete questionable samples silently.

For `plantdoc_review_queue.csv`, use `include` or `exclude` under `usable_decision`. Under
`disease_label_review`, use `confirmed`, `relabel:<normalized_label>`, `uncertain`, or `exclude`.
The command writes `reviewed_inventory.csv`; it does not overwrite the automatic audit.

## Data redistribution

Source licenses and attribution must be checked at the recorded revision. The repository should
publish download/preparation code and manifests rather than redistributing original images unless
the source license and publication plan explicitly permit it.
