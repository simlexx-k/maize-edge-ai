from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from maize_edge_ai.io import read_csv, write_json


def validate_milestone(
    project_root: Path,
    manifest_path: Path,
    split_dir: Path | None = None,
) -> dict[str, Any]:
    rows = read_csv(manifest_path)
    blockers: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    missing_paths = [
        row["source_path"] for row in rows if not (project_root / row["source_path"]).is_file()
    ]
    if missing_paths:
        blockers.append({"code": "missing_source_images", "count": len(missing_paths)})

    unreadable = [row for row in rows if row["usable"].lower() != "true"]
    if unreadable:
        warnings.append({"code": "excluded_or_unreadable_images", "count": len(unreadable)})

    pending = [row for row in rows if row["mapping_status"].startswith("pending")]
    if pending:
        blockers.append({"code": "pending_label_mapping", "count": len(pending)})

    unresolved_groups = [
        row for row in rows if row["group_source"].startswith("filename_not_found")
    ]
    if unresolved_groups:
        blockers.append({"code": "unverified_parent_groups", "count": len(unresolved_groups)})

    unreviewed_plantdoc = [
        row for row in rows if row["dataset"] == "plantdoc" and row["review_status"] == "unreviewed"
    ]
    if unreviewed_plantdoc:
        blockers.append({"code": "unreviewed_plantdoc_images", "count": len(unreviewed_plantdoc)})

    for field in ("exact_duplicate_group", "near_duplicate_group"):
        labels_by_group: dict[str, set[str]] = defaultdict(set)
        for row in rows:
            if row[field] and row["usable"].lower() == "true":
                labels_by_group[row[field]].add(row["normalized_label"])
        cross_label = [group for group, labels in labels_by_group.items() if len(labels) > 1]
        if cross_label:
            blockers.append({"code": f"cross_label_{field}", "count": len(cross_label)})

    if split_dir:
        all_splits_path = split_dir / "all_splits.csv"
        if not all_splits_path.exists():
            blockers.append({"code": "missing_split_manifest", "count": 1})
        else:
            split_rows = read_csv(all_splits_path)
            splits_by_group: dict[str, set[str]] = defaultdict(set)
            for row in split_rows:
                splits_by_group[f"{row['dataset']}:{row['split_group_id']}"].add(row["split"])
            overlaps = [group for group, splits in splits_by_group.items() if len(splits) > 1]
            if overlaps:
                blockers.append({"code": "split_group_leakage", "count": len(overlaps)})
            if any(row["split_status"] != "draft_ready_for_review" for row in split_rows):
                warnings.append({"code": "splits_not_freezable", "count": len(split_rows)})

    report = {
        "passed": not blockers,
        "images": len(rows),
        "blockers": blockers,
        "warnings": warnings,
    }
    write_json(project_root / "results/raw/milestone1_validation.json", report)
    return report
