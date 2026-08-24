from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from maize_edge_ai.data.acquire import SOURCES, acquire
from maize_edge_ai.data.contact_sheets import (
    generate_contact_sheets,
    generate_duplicate_candidate_sheet,
)
from maize_edge_ai.data.duplicates import audit_duplicates
from maize_edge_ai.data.inventory import run_inventory
from maize_edge_ai.data.review import apply_review_decisions
from maize_edge_ai.data.splits import create_draft_splits, freeze_draft_splits
from maize_edge_ai.data.validate import validate_milestone
from maize_edge_ai.io import find_project_root
from maize_edge_ai.training.baseline import train_baseline


def _path(project_root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else project_root / path


def _print(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="maize-edge",
        description="Reproducible maize Edge AI research pipeline",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    acquire_parser = subparsers.add_parser(
        "acquire", help="Clone official datasets and record revisions"
    )
    acquire_parser.add_argument("dataset", choices=["all", *SOURCES])

    audit_parser = subparsers.add_parser("audit", help="Inventory configured maize images")
    audit_parser.add_argument("--config", default="configs/datasets.toml")

    duplicate_parser = subparsers.add_parser("duplicates", help="Find exact and near duplicates")
    duplicate_parser.add_argument("--manifest", default="data/manifests/raw_inventory.csv")
    duplicate_parser.add_argument("--near-threshold", type=int, default=4)

    sheets_parser = subparsers.add_parser(
        "contact-sheets", help="Generate deterministic review sheets"
    )
    sheets_parser.add_argument("--manifest", default="data/manifests/audited_inventory.csv")
    sheets_parser.add_argument("--plantvillage-limit", type=int, default=100)
    sheets_parser.add_argument("--seed", type=int, default=20260823)

    duplicate_sheets_parser = subparsers.add_parser(
        "duplicate-sheets", help="Render duplicate candidates side by side for review"
    )
    duplicate_sheets_parser.add_argument(
        "--candidates", default="data/manifests/duplicate_candidates.csv"
    )

    review_parser = subparsers.add_parser(
        "apply-reviews", help="Apply human image and label decisions to a new manifest"
    )
    review_parser.add_argument("--manifest", default="data/manifests/audited_inventory.csv")
    review_parser.add_argument("--review-queue", default="data/manifests/plantdoc_review_queue.csv")
    review_parser.add_argument("--label-mapping", default="data/manifests/label_mapping.csv")

    split_parser = subparsers.add_parser("split", help="Create group-aware draft manifests")
    split_parser.add_argument("--manifest", default="data/manifests/audited_inventory.csv")
    split_parser.add_argument("--seed", type=int, default=20260823)
    split_parser.add_argument("--draft", action="store_true", required=True)

    validate_parser = subparsers.add_parser("validate", help="Run scientific freeze gates")
    validate_parser.add_argument("--manifest", default="data/manifests/audited_inventory.csv")
    validate_parser.add_argument("--split-dir", default="data/splits/draft")
    validate_parser.add_argument(
        "--report-only",
        action="store_true",
        help="Exit successfully while still reporting blockers",
    )

    freeze_parser = subparsers.add_parser(
        "freeze-splits", help="Freeze only fully validated manifests"
    )
    freeze_parser.add_argument("--manifest", default="data/manifests/audited_inventory.csv")
    freeze_parser.add_argument("--draft-dir", default="data/splits/draft")
    freeze_parser.add_argument(
        "--confirm",
        action="store_true",
        required=True,
        help="Acknowledge that confirmatory test manifests become immutable",
    )

    train_parser = subparsers.add_parser("train", help="Train the MobileNetV3-Small baseline")
    train_parser.add_argument("--config", default="configs/mobilenet_v3_small.toml")
    train_parser.add_argument(
        "--allow-draft",
        action="store_true",
        help="Development smoke test only; results are not scientifically reportable",
    )
    return parser


def _main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    project_root = find_project_root()

    if arguments.command == "acquire":
        _print(acquire(project_root, arguments.dataset))
    elif arguments.command == "audit":
        _print(run_inventory(project_root, _path(project_root, arguments.config)))
    elif arguments.command == "duplicates":
        _print(
            audit_duplicates(
                project_root,
                _path(project_root, arguments.manifest),
                arguments.near_threshold,
            )
        )
    elif arguments.command == "contact-sheets":
        _print(
            generate_contact_sheets(
                project_root,
                _path(project_root, arguments.manifest),
                arguments.plantvillage_limit,
                arguments.seed,
            )
        )
    elif arguments.command == "duplicate-sheets":
        _print(
            generate_duplicate_candidate_sheet(
                project_root,
                _path(project_root, arguments.candidates),
            )
        )
    elif arguments.command == "apply-reviews":
        _print(
            apply_review_decisions(
                project_root,
                _path(project_root, arguments.manifest),
                _path(project_root, arguments.review_queue),
                _path(project_root, arguments.label_mapping),
            )
        )
    elif arguments.command == "split":
        _print(
            create_draft_splits(
                project_root,
                _path(project_root, arguments.manifest),
                arguments.seed,
            )
        )
    elif arguments.command == "validate":
        report = validate_milestone(
            project_root,
            _path(project_root, arguments.manifest),
            _path(project_root, arguments.split_dir),
        )
        _print(report)
        return 0 if report["passed"] or arguments.report_only else 1
    elif arguments.command == "freeze-splits":
        _print(
            freeze_draft_splits(
                project_root,
                _path(project_root, arguments.manifest),
                _path(project_root, arguments.draft_dir),
            )
        )
    elif arguments.command == "train":
        _print(
            train_baseline(
                project_root,
                _path(project_root, arguments.config),
                arguments.allow_draft,
            )
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
