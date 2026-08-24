# Milestone 1 dataset audit

Audit date: 24 August 2026  
Status: **Draft manifests generated; confirmatory split freeze blocked pending expert review**

## Source provenance

| Dataset | Official repository | Revision |
|---|---|---|
| PlantVillage | `spMohanty/PlantVillage-Dataset` | `7f7ecc7e1eaca78107e3affe7cb5abd9427e139a` |
| Cropped-PlantDoc | `pratikkayal/PlantDoc-Dataset` | `5467f6012d78d1c446145d5f582da6096f852ae8` |
| PlantDoc parent images/annotations | `pratikkayal/PlantDoc-Object-Detection-Dataset` | `4730a233a555b30ee98e0879c63ad25d82407455` |

The dataset acquisition command recorded these revisions under `data/manifests/provenance/`.
No Kaggle or merged derivative was used.

## Maize image inventory

| Dataset | Proposed normalized label | Images |
|---|---|---:|
| PlantVillage | Gray leaf spot | 513 |
| PlantVillage | Healthy | 1,162 |
| PlantVillage | Leaf blight / NLB source label | 985 |
| PlantVillage | Rust | 1,192 |
| Cropped-PlantDoc | Gray leaf spot | 68 |
| Cropped-PlantDoc | Leaf blight | 192 |
| Cropped-PlantDoc | Rust | 116 |
| **Total** | | **4,228** |

All 4,228 configured images decoded successfully. Dimensions and source details are recorded in
`data/manifests/raw_inventory.csv` and `results/tables/dataset_image_dimensions.csv`.

## Group and parent-image audit

- The 3,852 PlantVillage maize images resolve to 3,109 filename-derived source-leaf groups using
  the same fallback identifier implemented by the official dataset loader. UUID and `copy` variants
  of the same source leaf therefore remain together.
- All 376 Cropped-PlantDoc maize images match a filename in the original detection repository.
- Those crops resolve to 372 parent-image groups.
- Four PlantDoc parent filenames occur across both official train and test directories and also carry
  conflicting Gray Leaf Spot versus Leaf Blight labels. A naive reuse of the official directories
  would therefore cause both parent leakage and contradictory ground truth.

The new draft split generator groups these records before allocation, so none can cross a generated
partition.

## Duplicate audit

Method:

- SHA-256 for exact duplicates;
- 64-bit difference hash with Hamming distance at most 4 for near-duplicate candidates;
- automatic candidates are retained for manual review rather than silently deleted.

Results:

- 3 exact duplicate groups, all cross-label PlantDoc conflicts;
- 15 non-exact perceptual candidates;
- 4 total cross-label candidates when exact and perceptual candidates are combined;
- no PlantVillage-to-PlantDoc candidate at the configured threshold.

The three exact conflicts and fourth near-identical conflict are variants of the same parent images
labelled as both Gray Leaf Spot and Leaf Blight. They block split freezing. Review material is in
`results/figures/duplicate_candidates.jpg` and decisions belong in
`data/manifests/duplicate_candidates.csv` plus the PlantDoc review queue.

## Label reconciliation status

The mapping `PlantDoc Corn leaf blight -> shared leaf_blight` remains
`pending_expert_reconciliation`. The filenames and contact sheets strongly suggest that the class
contains heterogeneous material, including Gray Leaf Spot and possibly other blight-like diseases.
Filename evidence alone is not sufficient to relabel it as Northern Leaf Blight.

Every PlantDoc maize image has therefore been placed in `plantdoc_review_queue.csv`. A qualified
reviewer should use:

- `confirmed` for an accepted proposed label;
- `relabel:<normalized_label>` for a corrected label;
- `uncertain` where a defensible ground-truth class cannot be assigned;
- `exclude` for diagrams, irrelevant images, unusable crops, or other exclusions.

## Draft partition design

The generator currently targets:

- PlantVillage: 70% train, 15% validation, 15% controlled test;
- PlantDoc: 15% pilot, 45% adaptation train, 15% adaptation validation, 25% final locked test.

Current allocations closely match those ratios while preserving parent and duplicate groups. They
remain marked `draft_blocked`; they must be regenerated after review and may not support reported
model results yet.

## Blocking items

1. Review all 376 PlantDoc maize images.
2. Resolve the PlantDoc leaf-blight disease mapping with suitable pathology expertise.
3. Resolve or exclude the four cross-label duplicate/parent conflicts.
4. Apply review decisions, regenerate draft manifests, and rerun validation.
5. Freeze the manifests only after the validation report passes.

The training command rejects non-frozen manifests by default.

