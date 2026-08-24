from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import median
from typing import Any

from PIL import Image, UnidentifiedImageError

from maize_edge_ai.config import load_toml
from maize_edge_ai.data.schema import MANIFEST_FIELDS
from maize_edge_ai.io import read_json, sha256_file, stable_id, write_csv, write_json

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
REVIEW_QUEUE_FIELDS = [
    "image_id",
    "source_path",
    "original_label",
    "proposed_normalized_label",
    "mapping_status",
    "image_quality_review",
    "disease_label_review",
    "usable_decision",
    "reviewer",
    "review_notes",
]


def difference_hash(image: Image.Image, size: int = 8) -> str:
    resampling = getattr(Image, "Resampling", Image).LANCZOS
    grayscale = image.convert("L").resize((size + 1, size), resampling)
    pixels = list(grayscale.get_flattened_data())
    value = 0
    for row in range(size):
        offset = row * (size + 1)
        for column in range(size):
            value = (value << 1) | int(pixels[offset + column] > pixels[offset + column + 1])
    return f"{value:0{size * size // 4}x}"


def _load_revision(project_root: Path, dataset_key: str) -> str:
    names = {
        "plantvillage": "plantvillage.json",
        "plantdoc": "plantdoc-cropped.json",
    }
    path = project_root / "data/manifests/provenance" / names[dataset_key]
    return read_json(path).get("git_revision", "unrecorded") if path.exists() else "unrecorded"


def load_plantvillage_leaf_map(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, dict):
        raise ValueError(f"Unexpected PlantVillage leaf-map format: {path}")
    return {str(key).lower().strip(): [str(item) for item in value] for key, value in raw.items()}


def load_plantdoc_parent_index(project_root: Path) -> dict[str, set[str]]:
    detection_root = project_root / "data/raw/plantdoc-detection"
    index: dict[str, set[str]] = {}
    for source_split, filename in (
        ("official_train", "train_labels.csv"),
        ("official_test", "test_labels.csv"),
    ):
        path = detection_root / filename
        if not path.exists():
            continue
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                index.setdefault(row["filename"], set()).add(source_split)
    return index


def plantvillage_leaf_identifier(filename: str) -> str:
    """Match the grouping fallback implemented by the official dataset loader."""
    identifier = filename.replace("_final_masked", "")
    if "___" in identifier:
        identifier = identifier.split("___")[-1]
    identifier = identifier.split("copy")[0]
    for extension in (".jpg", ".JPG", ".jpeg", ".JPEG", ".png", ".PNG"):
        identifier = identifier.replace(extension, "")
    return identifier.strip().lower()


def _source_split(dataset_key: str, relative_dataset_path: Path) -> str:
    if dataset_key == "plantdoc" and relative_dataset_path.parts:
        candidate = relative_dataset_path.parts[0].lower()
        if candidate in {"train", "test"}:
            return f"official_{candidate}"
    return "unspecified"


def _parent_group(
    dataset_key: str,
    relative_dataset_path: Path,
    leaf_map: dict[str, list[str]],
    plantdoc_parent_index: dict[str, set[str]],
) -> tuple[str, str]:
    if dataset_key == "plantvillage":
        class_name = relative_dataset_path.parts[2]
        identifier = plantvillage_leaf_identifier(relative_dataset_path.name)
        suggestions = leaf_map.get(identifier, [])
        if len(suggestions) == 1:
            leaf_id = suggestions[0]
            return f"pv_leaf:{leaf_id}", "official_leaf_map"
        for suggestion in suggestions:
            if class_name in suggestion:
                return f"pv_leaf:{suggestion}", "official_leaf_map"
        # This is the explicit fallback in the official Hugging Face loader. It groups UUID/copy
        # variants by the underlying source filename, including maize classes absent from leaf-map.
        return f"pv_fallback:{identifier}", "official_loader_fallback_identifier"

    filename = relative_dataset_path.name
    if filename in plantdoc_parent_index:
        compact_name = filename[:60].replace(" ", "_")
        return (
            f"pd_parent:{stable_id(filename)}:{compact_name}",
            "plantdoc_detection_filename_match",
        )
    return f"pd_unresolved:{stable_id(filename)}", "filename_not_found_in_detection_dataset"


def build_inventory(
    project_root: Path,
    config_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    config = load_toml(config_path)
    records: list[dict[str, Any]] = []
    configured_datasets = config["datasets"]
    plantdoc_parent_index = load_plantdoc_parent_index(project_root)

    for dataset_key, dataset_config in configured_datasets.items():
        dataset_root = project_root / dataset_config["root"]
        if not dataset_root.exists():
            raise FileNotFoundError(
                f"Missing {dataset_config['display_name']} at "
                f"{dataset_root.relative_to(project_root)}; "
                f"run `maize-edge acquire all` first"
            )
        leaf_map = (
            load_plantvillage_leaf_map(dataset_root / dataset_config["leaf_map"])
            if dataset_key == "plantvillage"
            else {}
        )
        revision = _load_revision(project_root, dataset_key)

        for class_config in dataset_config["classes"]:
            paths: set[Path] = set()
            for pattern in class_config["patterns"]:
                paths.update(
                    path
                    for path in dataset_root.glob(pattern)
                    if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
                )
            for path in sorted(paths):
                relative_dataset_path = path.relative_to(dataset_root)
                relative_project_path = path.relative_to(project_root)
                parent_id, group_source = _parent_group(
                    dataset_key,
                    relative_dataset_path,
                    leaf_map,
                    plantdoc_parent_index,
                )
                record: dict[str, Any] = {field: "" for field in MANIFEST_FIELDS}
                record.update(
                    {
                        "image_id": stable_id(dataset_key, relative_dataset_path.as_posix()),
                        "dataset": dataset_key,
                        "dataset_version": revision,
                        "domain": dataset_config["domain"],
                        "source_split": _source_split(dataset_key, relative_dataset_path),
                        "source_path": relative_project_path.as_posix(),
                        "parent_image_id": parent_id,
                        "group_source": group_source,
                        "original_label": class_config["raw_label"],
                        "normalized_label": class_config["normalized_label"],
                        "mapping_status": class_config["mapping_status"],
                        "file_size_bytes": path.stat().st_size,
                        "sha256": sha256_file(path),
                        "review_status": "unreviewed",
                        "usable": "true",
                    }
                )
                try:
                    with Image.open(path) as image:
                        image.load()
                        record.update(
                            {
                                "width": image.width,
                                "height": image.height,
                                "mode": image.mode,
                                "file_format": image.format or path.suffix.lstrip(".").upper(),
                                "dhash": difference_hash(image),
                            }
                        )
                except (OSError, UnidentifiedImageError, ValueError) as error:
                    record.update(
                        {
                            "usable": "false",
                            "review_status": "automatic_exclusion",
                            "exclusion_reason": "unreadable_image",
                            "notes": str(error),
                        }
                    )
                records.append(record)

    records.sort(key=lambda item: (item["dataset"], item["normalized_label"], item["source_path"]))
    counts = Counter((record["dataset"], record["normalized_label"]) for record in records)
    summary = {
        "schema_version": config["study"]["schema_version"],
        "total_images": len(records),
        "unreadable_images": sum(record["usable"] == "false" for record in records),
        "unresolved_group_images": sum(
            record["group_source"].startswith("filename_not_found") for record in records
        ),
        "class_counts": [
            {"dataset": dataset, "normalized_label": label, "images": count}
            for (dataset, label), count in sorted(counts.items())
        ],
    }
    return records, summary


def run_inventory(project_root: Path, config_path: Path) -> dict[str, Any]:
    records, summary = build_inventory(project_root, config_path)
    config = load_toml(config_path)
    manifest_dir = project_root / "data/manifests"
    write_csv(manifest_dir / "raw_inventory.csv", records, MANIFEST_FIELDS)
    write_json(manifest_dir / "dataset_summary.json", summary)
    write_csv(
        project_root / "results/tables/dataset_class_counts.csv",
        summary["class_counts"],
        ["dataset", "normalized_label", "images"],
    )

    mapping_rows = []
    for dataset, dataset_config in config["datasets"].items():
        for class_config in dataset_config["classes"]:
            mapping_rows.append(
                {
                    "dataset": dataset,
                    "domain": dataset_config["domain"],
                    "raw_label": class_config["raw_label"],
                    "normalized_label": class_config["normalized_label"],
                    "mapping_status": class_config["mapping_status"],
                }
            )
    write_csv(
        manifest_dir / "label_mapping.csv",
        mapping_rows,
        ["dataset", "domain", "raw_label", "normalized_label", "mapping_status"],
    )

    review_rows = [
        {
            "image_id": row["image_id"],
            "source_path": row["source_path"],
            "original_label": row["original_label"],
            "proposed_normalized_label": row["normalized_label"],
            "mapping_status": row["mapping_status"],
            "image_quality_review": "pending",
            "disease_label_review": "pending",
            "usable_decision": "pending",
            "reviewer": "",
            "review_notes": "",
        }
        for row in records
        if row["dataset"] == "plantdoc"
    ]
    write_csv(manifest_dir / "plantdoc_review_queue.csv", review_rows, REVIEW_QUEUE_FIELDS)

    dimension_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in records:
        dimension_groups.setdefault((row["dataset"], row["normalized_label"]), []).append(row)
    dimension_rows = []
    for (dataset, label), group in sorted(dimension_groups.items()):
        widths = [int(row["width"]) for row in group if row["width"]]
        heights = [int(row["height"]) for row in group if row["height"]]
        dimension_rows.append(
            {
                "dataset": dataset,
                "normalized_label": label,
                "images": len(group),
                "width_min": min(widths),
                "width_median": median(widths),
                "width_max": max(widths),
                "height_min": min(heights),
                "height_median": median(heights),
                "height_max": max(heights),
            }
        )
    write_csv(
        project_root / "results/tables/dataset_image_dimensions.csv",
        dimension_rows,
        [
            "dataset",
            "normalized_label",
            "images",
            "width_min",
            "width_median",
            "width_max",
            "height_min",
            "height_median",
            "height_max",
        ],
    )
    return summary
