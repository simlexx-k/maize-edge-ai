from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from maize_edge_ai.io import write_json


@dataclass(frozen=True)
class DatasetSource:
    name: str
    url: str
    destination: str


SOURCES = {
    "plantvillage": DatasetSource(
        "plantvillage",
        "https://github.com/spMohanty/PlantVillage-Dataset.git",
        "data/raw/plantvillage",
    ),
    "plantdoc-cropped": DatasetSource(
        "plantdoc-cropped",
        "https://github.com/pratikkayal/PlantDoc-Dataset.git",
        "data/raw/plantdoc-cropped",
    ),
    "plantdoc-detection": DatasetSource(
        "plantdoc-detection",
        "https://github.com/pratikkayal/PlantDoc-Object-Detection-Dataset.git",
        "data/raw/plantdoc-detection",
    ),
}


def _run_git(arguments: list[str], cwd: Path | None = None) -> str:
    completed = subprocess.run(
        ["git", *arguments],
        cwd=cwd,
        check=True,
        text=True,
        capture_output=True,
    )
    return completed.stdout.strip()


def acquire_dataset(project_root: Path, source: DatasetSource) -> dict[str, str]:
    destination = project_root / source.destination
    if destination.exists():
        if not (destination / ".git").exists():
            raise RuntimeError(
                "Refusing to replace existing non-Git directory: "
                f"{destination.relative_to(project_root)}"
            )
        remote = _run_git(["remote", "get-url", "origin"], cwd=destination)
        if remote.removesuffix(".git") != source.url.removesuffix(".git"):
            raise RuntimeError(f"Unexpected origin for {source.name}: {remote}")
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        _run_git(["clone", "--depth", "1", source.url, str(destination)])

    revision = _run_git(["rev-parse", "HEAD"], cwd=destination)
    branch = _run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=destination)
    dirty = bool(_run_git(["status", "--porcelain"], cwd=destination))
    record = {
        "dataset": source.name,
        "source_url": source.url,
        "local_path": source.destination,
        "git_revision": revision,
        "git_branch": branch,
        "working_tree_dirty": str(dirty).lower(),
        "recorded_at_utc": datetime.now(UTC).isoformat(),
    }
    write_json(project_root / "data/manifests/provenance" / f"{source.name}.json", record)
    return record


def acquire(project_root: Path, selection: str) -> list[dict[str, str]]:
    selected = list(SOURCES.values()) if selection == "all" else [SOURCES[selection]]
    return [acquire_dataset(project_root, source) for source in selected]
