from __future__ import annotations

import random
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from maize_edge_ai.data.duplicates import UnionFind
from maize_edge_ai.data.schema import SPLIT_FIELDS
from maize_edge_ai.io import read_csv, stable_id, write_csv, write_json

PV_RATIOS = {"pv_train": 0.70, "pv_val": 0.15, "pv_test": 0.15}
PD_RATIOS = {
    "pd_pilot": 0.15,
    "pd_adaptation_train": 0.45,
    "pd_adaptation_val": 0.15,
    "pd_final_test": 0.25,
}


def _component_groups(rows: list[dict[str, str]]) -> list[tuple[str, list[int]]]:
    union_find = UnionFind(len(rows))
    seen: dict[tuple[str, str], int] = {}
    group_fields = ("parent_image_id", "exact_duplicate_group", "near_duplicate_group")
    for index, row in enumerate(rows):
        for field in group_fields:
            value = row[field]
            if not value:
                continue
            key = (field, value)
            if key in seen:
                union_find.union(index, seen[key])
            else:
                seen[key] = index

    members: dict[int, list[int]] = defaultdict(list)
    for index in range(len(rows)):
        members[union_find.find(index)].append(index)
    result = []
    for indices in members.values():
        group_id = "group:" + stable_id(*(rows[index]["image_id"] for index in sorted(indices)))
        result.append((group_id, indices))
    return sorted(result, key=lambda item: item[0])


def _assign_groups(
    rows: list[dict[str, str]],
    groups: list[tuple[str, list[int]]],
    ratios: dict[str, float],
    seed: int,
) -> dict[int, tuple[str, str]]:
    totals = Counter(row["normalized_label"] for row in rows)
    targets = {
        label: {split: count * ratio for split, ratio in ratios.items()}
        for label, count in totals.items()
    }
    current = {label: Counter() for label in totals}
    randomizer = random.Random(seed)
    shuffled = list(groups)
    randomizer.shuffle(shuffled)
    shuffled.sort(key=lambda item: len(item[1]), reverse=True)

    assignments: dict[int, tuple[str, str]] = {}
    for group_id, indices in shuffled:
        group_counts = Counter(rows[index]["normalized_label"] for index in indices)

        def deficit_score(split: str, counts: Counter[str] = group_counts) -> float:
            score = 0.0
            for label, count in counts.items():
                target = max(targets[label][split], 1.0)
                normalized_deficit = (target - current[label][split]) / target
                score += normalized_deficit * count
            return score

        chosen = max(ratios, key=lambda split: (deficit_score(split), ratios[split], split))
        for label, count in group_counts.items():
            current[label][chosen] += count
        for index in indices:
            assignments[index] = (chosen, group_id)
    return assignments


def create_draft_splits(
    project_root: Path,
    manifest_path: Path,
    seed: int = 20260823,
) -> dict[str, Any]:
    input_rows = [
        row
        for row in read_csv(manifest_path)
        if row["usable"].lower() == "true"
        and row["normalized_label"] in {"rust", "gray_leaf_spot", "leaf_blight"}
    ]
    output_rows: list[dict[str, str]] = []
    blockers: list[str] = []
    if any(row["mapping_status"].startswith("pending") for row in input_rows):
        blockers.append("pending_label_mapping")
    if any(row["group_source"].startswith("filename_not_found") for row in input_rows):
        blockers.append("unverified_parent_groups")
    if any(
        row["review_status"] == "unreviewed" for row in input_rows if row["dataset"] == "plantdoc"
    ):
        blockers.append("unreviewed_plantdoc_images")

    for dataset, ratios in (("plantvillage", PV_RATIOS), ("plantdoc", PD_RATIOS)):
        rows = [row for row in input_rows if row["dataset"] == dataset]
        groups = _component_groups(rows)
        assignments = _assign_groups(rows, groups, ratios, seed)
        for index, row in enumerate(rows):
            split, group_id = assignments[index]
            output = dict(row)
            output.update(
                {
                    "split": split,
                    "split_group_id": group_id,
                    "split_seed": str(seed),
                    "split_status": "draft_blocked" if blockers else "draft_ready_for_review",
                }
            )
            output_rows.append(output)

    output_dir = project_root / "data/splits/draft"
    output_rows.sort(key=lambda row: (row["split"], row["normalized_label"], row["image_id"]))
    write_csv(output_dir / "all_splits.csv", output_rows, SPLIT_FIELDS)
    for split in (*PV_RATIOS, *PD_RATIOS):
        write_csv(
            output_dir / f"{split}.csv",
            (row for row in output_rows if row["split"] == split),
            SPLIT_FIELDS,
        )

    counts = Counter((row["split"], row["normalized_label"]) for row in output_rows)
    summary = {
        "status": "draft_blocked" if blockers else "draft_ready_for_review",
        "blockers": sorted(set(blockers)),
        "seed": seed,
        "counts": [
            {"split": split, "normalized_label": label, "images": count}
            for (split, label), count in sorted(counts.items())
        ],
    }
    write_json(output_dir / "split_summary.json", summary)
    return summary


def freeze_draft_splits(
    project_root: Path,
    manifest_path: Path,
    draft_dir: Path,
) -> dict[str, Any]:
    from maize_edge_ai.data.validate import validate_milestone

    report = validate_milestone(project_root, manifest_path, draft_dir)
    if not report["passed"]:
        codes = ", ".join(item["code"] for item in report["blockers"])
        raise RuntimeError(f"Cannot freeze splits while validation blockers remain: {codes}")
    draft_rows = read_csv(draft_dir / "all_splits.csv")
    freeze_tag = datetime.now(UTC).strftime("frozen_%Y%m%dT%H%M%SZ")
    for row in draft_rows:
        row["split_status"] = freeze_tag
    frozen_dir = project_root / "data/splits/frozen"
    write_csv(frozen_dir / "all_splits.csv", draft_rows, SPLIT_FIELDS)
    for split in (*PV_RATIOS, *PD_RATIOS):
        write_csv(
            frozen_dir / f"{split}.csv",
            (row for row in draft_rows if row["split"] == split),
            SPLIT_FIELDS,
        )
    summary = {
        "status": freeze_tag,
        "images": len(draft_rows),
        "source_manifest": manifest_path.relative_to(project_root).as_posix(),
        "source_draft": draft_dir.relative_to(project_root).as_posix(),
    }
    write_json(frozen_dir / "freeze_record.json", summary)
    return summary
