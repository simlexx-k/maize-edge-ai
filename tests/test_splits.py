from maize_edge_ai.data.splits import _assign_groups, _component_groups


def _row(image_id: str, label: str, parent: str) -> dict[str, str]:
    return {
        "image_id": image_id,
        "normalized_label": label,
        "parent_image_id": parent,
        "exact_duplicate_group": "",
        "near_duplicate_group": "",
    }


def test_parent_group_never_crosses_split() -> None:
    rows = [
        _row("a", "rust", "leaf-1"),
        _row("b", "rust", "leaf-1"),
        _row("c", "rust", "leaf-2"),
        _row("d", "gray_leaf_spot", "leaf-3"),
        _row("e", "gray_leaf_spot", "leaf-4"),
        _row("f", "leaf_blight", "leaf-5"),
    ]
    groups = _component_groups(rows)
    assignments = _assign_groups(rows, groups, {"train": 0.7, "test": 0.3}, seed=7)

    assert assignments[0][0] == assignments[1][0]
    assert assignments[0][1] == assignments[1][1]


def test_group_assignment_tracks_requested_ratios() -> None:
    rows = [_row(str(index), "rust", f"leaf-{index}") for index in range(100)]
    groups = _component_groups(rows)
    assignments = _assign_groups(
        rows,
        groups,
        {"train": 0.70, "val": 0.15, "test": 0.15},
        seed=7,
    )
    counts = {
        split: sum(assignment[0] == split for assignment in assignments.values())
        for split in ("train", "val", "test")
    }

    assert abs(counts["train"] - 70) <= 2
    assert abs(counts["val"] - 15) <= 2
    assert abs(counts["test"] - 15) <= 2
