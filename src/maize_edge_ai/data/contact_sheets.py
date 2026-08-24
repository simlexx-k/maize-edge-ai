from __future__ import annotations

import random
from collections import defaultdict
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps

from maize_edge_ai.io import read_csv, write_csv

INDEX_FIELDS = ["dataset", "normalized_label", "available", "shown", "sheet_path"]


def _render_sheet(
    project_root: Path,
    rows: list[dict[str, str]],
    output_path: Path,
    columns: int = 5,
    tile_width: int = 220,
    tile_height: int = 190,
) -> None:
    image_height = tile_height - 32
    sheet_rows = (len(rows) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * tile_width, sheet_rows * tile_height), "white")
    draw = ImageDraw.Draw(canvas)
    resampling = getattr(Image, "Resampling", Image).LANCZOS

    for index, row in enumerate(rows):
        left = (index % columns) * tile_width
        top = (index // columns) * tile_height
        source = project_root / row["source_path"]
        try:
            with Image.open(source) as image:
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((tile_width - 8, image_height - 8), resampling)
                x = left + (tile_width - image.width) // 2
                y = top + (image_height - image.height) // 2
                canvas.paste(image, (x, y))
        except OSError:
            draw.rectangle((left + 4, top + 4, left + tile_width - 4, top + image_height - 4))
            draw.text((left + 8, top + 8), "UNREADABLE", fill="red")
        caption = f"{row['image_id']}  {Path(row['source_path']).name[:22]}"
        draw.text((left + 5, top + image_height + 3), caption, fill="black")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, quality=90, optimize=True)


def generate_contact_sheets(
    project_root: Path,
    manifest_path: Path,
    plantvillage_limit: int = 100,
    seed: int = 20260823,
) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    for row in read_csv(manifest_path):
        if row["usable"].lower() == "true":
            grouped[(row["dataset"], row["normalized_label"])].append(row)

    randomizer = random.Random(seed)
    index_rows: list[dict[str, Any]] = []
    output_dir = project_root / "results/figures/contact_sheets"
    for (dataset, label), rows in sorted(grouped.items()):
        rows = sorted(rows, key=lambda row: row["image_id"])
        if dataset == "plantvillage" and len(rows) > plantvillage_limit:
            rows = sorted(
                randomizer.sample(rows, plantvillage_limit), key=lambda row: row["image_id"]
            )
        output_path = output_dir / f"{dataset}__{label}.jpg"
        _render_sheet(project_root, rows, output_path)
        index_rows.append(
            {
                "dataset": dataset,
                "normalized_label": label,
                "available": len(grouped[(dataset, label)]),
                "shown": len(rows),
                "sheet_path": output_path.relative_to(project_root).as_posix(),
            }
        )
    write_csv(output_dir / "index.csv", index_rows, INDEX_FIELDS)
    return index_rows


def generate_duplicate_candidate_sheet(
    project_root: Path,
    candidates_path: Path,
    output_path: Path | None = None,
) -> dict[str, Any]:
    candidates = read_csv(candidates_path)
    output_path = output_path or project_root / "results/figures/duplicate_candidates.jpg"
    tile_width = 320
    image_height = 220
    row_height = 270
    canvas = Image.new("RGB", (tile_width * 2, max(1, len(candidates)) * row_height), "white")
    draw = ImageDraw.Draw(canvas)
    resampling = getattr(Image, "Resampling", Image).LANCZOS

    for row_index, candidate in enumerate(candidates):
        top = row_index * row_height
        title = (
            f"{candidate['candidate_id']}  {candidate['hash_type']} "
            f"d={candidate['hamming_distance']} cross-label={candidate['cross_label']}"
        )
        draw.text((5, top + 3), title, fill="black")
        for column, side in enumerate(("left", "right")):
            left = column * tile_width
            path = project_root / candidate[f"{side}_path"]
            try:
                with Image.open(path) as image:
                    image = ImageOps.exif_transpose(image).convert("RGB")
                    image.thumbnail((tile_width - 10, image_height - 8), resampling)
                    x = left + (tile_width - image.width) // 2
                    y = top + 24 + (image_height - image.height) // 2
                    canvas.paste(image, (x, y))
            except OSError:
                draw.text((left + 5, top + 35), "UNREADABLE", fill="red")
            caption = f"{candidate[f'{side}_label']} | {path.name[:42]}"
            draw.text((left + 5, top + 244), caption, fill="black")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, quality=92, optimize=True)
    return {
        "candidates": len(candidates),
        "sheet_path": output_path.relative_to(project_root).as_posix(),
    }
