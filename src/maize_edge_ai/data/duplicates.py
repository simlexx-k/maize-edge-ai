from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from maize_edge_ai.data.schema import MANIFEST_FIELDS
from maize_edge_ai.io import read_csv, stable_id, write_csv, write_json

CANDIDATE_FIELDS = [
    "candidate_id",
    "left_image_id",
    "right_image_id",
    "left_dataset",
    "right_dataset",
    "left_label",
    "right_label",
    "left_path",
    "right_path",
    "hash_type",
    "hamming_distance",
    "cross_dataset",
    "cross_label",
    "review_status",
    "review_notes",
]


class UnionFind:
    def __init__(self, size: int) -> None:
        self.parent = list(range(size))
        self.rank = [0] * size

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: int, right: int) -> None:
        left_root = self.find(left)
        right_root = self.find(right)
        if left_root == right_root:
            return
        if self.rank[left_root] < self.rank[right_root]:
            left_root, right_root = right_root, left_root
        self.parent[right_root] = left_root
        if self.rank[left_root] == self.rank[right_root]:
            self.rank[left_root] += 1


def hamming_distance(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


def _assign_groups(
    rows: list[dict[str, str]],
    union_find: UnionFind,
    prefix: str,
) -> dict[int, str]:
    members: dict[int, list[int]] = defaultdict(list)
    for index in range(len(rows)):
        members[union_find.find(index)].append(index)
    result: dict[int, str] = {}
    grouped = [indices for indices in members.values() if len(indices) > 1]
    grouped.sort(key=lambda indices: min(rows[index]["image_id"] for index in indices))
    for number, indices in enumerate(grouped, start=1):
        group_id = f"{prefix}:{number:05d}"
        for index in indices:
            result[index] = group_id
    return result


def audit_duplicates(
    project_root: Path,
    manifest_path: Path,
    near_threshold: int = 4,
) -> dict[str, Any]:
    rows = read_csv(manifest_path)
    exact_union = UnionFind(len(rows))
    near_union = UnionFind(len(rows))
    candidates: list[dict[str, str]] = []
    exact_by_digest: dict[str, list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        if row["usable"].lower() == "true" and row["sha256"]:
            exact_by_digest[row["sha256"]].append(index)

    exact_pairs = 0
    for indices in exact_by_digest.values():
        if len(indices) > 1:
            anchor = indices[0]
            for index in indices[1:]:
                exact_union.union(anchor, index)
                near_union.union(anchor, index)
                exact_pairs += 1
            for position, left_index in enumerate(indices):
                left = rows[left_index]
                for right_index in indices[position + 1 :]:
                    right = rows[right_index]
                    candidates.append(
                        {
                            "candidate_id": stable_id(left["image_id"], right["image_id"]),
                            "left_image_id": left["image_id"],
                            "right_image_id": right["image_id"],
                            "left_dataset": left["dataset"],
                            "right_dataset": right["dataset"],
                            "left_label": left["normalized_label"],
                            "right_label": right["normalized_label"],
                            "left_path": left["source_path"],
                            "right_path": right["source_path"],
                            "hash_type": "sha256",
                            "hamming_distance": "0",
                            "cross_dataset": str(left["dataset"] != right["dataset"]).lower(),
                            "cross_label": str(
                                left["normalized_label"] != right["normalized_label"]
                            ).lower(),
                            "review_status": "pending",
                            "review_notes": "",
                        }
                    )

    usable_indices = [
        index for index, row in enumerate(rows) if row["usable"].lower() == "true" and row["dhash"]
    ]
    for position, left_index in enumerate(usable_indices):
        left = rows[left_index]
        for right_index in usable_indices[position + 1 :]:
            right = rows[right_index]
            if left["sha256"] == right["sha256"]:
                continue
            distance = hamming_distance(left["dhash"], right["dhash"])
            if distance > near_threshold:
                continue
            near_union.union(left_index, right_index)
            candidates.append(
                {
                    "candidate_id": stable_id(left["image_id"], right["image_id"]),
                    "left_image_id": left["image_id"],
                    "right_image_id": right["image_id"],
                    "left_dataset": left["dataset"],
                    "right_dataset": right["dataset"],
                    "left_label": left["normalized_label"],
                    "right_label": right["normalized_label"],
                    "left_path": left["source_path"],
                    "right_path": right["source_path"],
                    "hash_type": "dhash64",
                    "hamming_distance": str(distance),
                    "cross_dataset": str(left["dataset"] != right["dataset"]).lower(),
                    "cross_label": str(
                        left["normalized_label"] != right["normalized_label"]
                    ).lower(),
                    "review_status": "pending",
                    "review_notes": "",
                }
            )

    exact_groups = _assign_groups(rows, exact_union, "exact")
    near_groups = _assign_groups(rows, near_union, "near")
    for index, row in enumerate(rows):
        row["exact_duplicate_group"] = exact_groups.get(index, "")
        row["near_duplicate_group"] = near_groups.get(index, "")

    output_dir = project_root / "data/manifests"
    write_csv(output_dir / "audited_inventory.csv", rows, MANIFEST_FIELDS)
    write_csv(output_dir / "duplicate_candidates.csv", candidates, CANDIDATE_FIELDS)
    summary = {
        "images": len(rows),
        "exact_duplicate_pairs_after_first_member": exact_pairs,
        "exact_duplicate_groups": len(set(exact_groups.values())),
        "duplicate_candidates": len(candidates),
        "near_duplicate_candidates": sum(
            candidate["hash_type"] == "dhash64" for candidate in candidates
        ),
        "near_duplicate_groups": len(set(near_groups.values())),
        "near_hash": "dhash64",
        "near_hamming_threshold": near_threshold,
        "cross_dataset_candidates": sum(
            candidate["cross_dataset"] == "true" for candidate in candidates
        ),
        "cross_label_candidates": sum(
            candidate["cross_label"] == "true" for candidate in candidates
        ),
    }
    write_json(output_dir / "duplicate_summary.json", summary)
    return summary
