from __future__ import annotations

from pathlib import Path
from typing import Any

from maize_edge_ai.data.schema import MANIFEST_FIELDS
from maize_edge_ai.io import read_csv, write_csv, write_json

ALLOWED_LABELS = {"rust", "gray_leaf_spot", "leaf_blight", "healthy"}


def apply_review_decisions(
    project_root: Path,
    manifest_path: Path,
    review_queue_path: Path,
    label_mapping_path: Path,
) -> dict[str, Any]:
    rows = read_csv(manifest_path)
    reviews = {row["image_id"]: row for row in read_csv(review_queue_path)}
    mapping_status = {
        (row["dataset"], row["raw_label"]): row["mapping_status"]
        for row in read_csv(label_mapping_path)
    }
    reviewed = 0
    included = 0
    excluded = 0
    relabelled = 0

    for row in rows:
        row["mapping_status"] = mapping_status.get(
            (row["dataset"], row["original_label"]), row["mapping_status"]
        )
        decision = reviews.get(row["image_id"])
        if decision is None:
            continue
        disease_review = decision["disease_label_review"].strip().lower()
        usability = decision["usable_decision"].strip().lower()
        if disease_review == "pending" or usability == "pending":
            continue
        if usability not in {"include", "exclude"}:
            raise ValueError(
                f"Invalid usable_decision for {row['image_id']}: {decision['usable_decision']}"
            )

        reviewed += 1
        row["notes"] = decision["review_notes"].strip()
        if usability == "exclude" or disease_review in {"exclude", "uncertain"}:
            row["usable"] = "false"
            row["review_status"] = "reviewed_excluded"
            row["exclusion_reason"] = (
                "uncertain_disease_label"
                if disease_review == "uncertain"
                else "manual_review_exclusion"
            )
            excluded += 1
            continue

        if disease_review.startswith("relabel:"):
            new_label = disease_review.partition(":")[2].strip()
            if new_label not in ALLOWED_LABELS:
                raise ValueError(f"Invalid replacement label for {row['image_id']}: {new_label}")
            row["normalized_label"] = new_label
            relabelled += 1
        elif disease_review != "confirmed":
            raise ValueError(
                f"Use confirmed, relabel:<label>, uncertain, or exclude for {row['image_id']}"
            )
        row["usable"] = "true"
        row["review_status"] = "reviewed_included"
        row["exclusion_reason"] = ""
        included += 1

    output_path = project_root / "data/manifests/reviewed_inventory.csv"
    write_csv(output_path, rows, MANIFEST_FIELDS)
    summary = {
        "images": len(rows),
        "reviewed_decisions_applied": reviewed,
        "included": included,
        "excluded": excluded,
        "relabelled": relabelled,
        "remaining_unreviewed_plantdoc": sum(
            row["dataset"] == "plantdoc" and row["review_status"] == "unreviewed" for row in rows
        ),
        "pending_mapping_images": sum(row["mapping_status"].startswith("pending") for row in rows),
        "output_manifest": output_path.relative_to(project_root).as_posix(),
    }
    write_json(project_root / "data/manifests/review_application_summary.json", summary)
    return summary
