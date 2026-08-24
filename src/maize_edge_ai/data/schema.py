from __future__ import annotations

MANIFEST_FIELDS = [
    "image_id",
    "dataset",
    "dataset_version",
    "domain",
    "source_split",
    "source_path",
    "parent_image_id",
    "group_source",
    "original_label",
    "normalized_label",
    "mapping_status",
    "width",
    "height",
    "mode",
    "file_format",
    "file_size_bytes",
    "sha256",
    "dhash",
    "exact_duplicate_group",
    "near_duplicate_group",
    "review_status",
    "usable",
    "exclusion_reason",
    "notes",
]


SPLIT_FIELDS = [*MANIFEST_FIELDS, "split", "split_group_id", "split_seed", "split_status"]
