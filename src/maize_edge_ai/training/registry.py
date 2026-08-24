from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import UTC, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from maize_edge_ai.io import atomic_write_text, manifest_digest, stable_id, write_json


def _git_revision(project_root: Path) -> str:
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=project_root,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        return completed.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unavailable"


def _package_version(name: str) -> str:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "not-installed"


def create_run(
    project_root: Path,
    experiment_name: str,
    config_path: Path,
    manifests: list[Path],
    seed: int,
) -> tuple[str, Path, dict[str, Any]]:
    timestamp = datetime.now(UTC)
    short_id = stable_id(experiment_name, str(seed), length=8)
    run_id = f"{timestamp.strftime('%Y%m%dT%H%M%SZ')}-{short_id}"
    run_dir = project_root / "experiments/runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    record = {
        "run_id": run_id,
        "experiment_name": experiment_name,
        "created_at_utc": timestamp.isoformat(),
        "git_revision": _git_revision(project_root),
        "config_path": config_path.relative_to(project_root).as_posix(),
        "config_sha256": manifest_digest(config_path),
        "manifests": {
            path.relative_to(project_root).as_posix(): manifest_digest(path) for path in manifests
        },
        "seed": seed,
        "python": sys.version,
        "platform": platform.platform(),
        "packages": {
            "Pillow": _package_version("Pillow"),
            "torch": _package_version("torch"),
            "torchvision": _package_version("torchvision"),
        },
        "status": "running",
    }
    write_json(run_dir / "metadata.json", record)
    registry_path = project_root / "experiments/registry.jsonl"
    existing = registry_path.read_text(encoding="utf-8") if registry_path.exists() else ""
    atomic_write_text(registry_path, existing + json.dumps(record, sort_keys=True) + "\n")
    return run_id, run_dir, record


def finish_run(run_dir: Path, record: dict[str, Any], status: str, results: dict[str, Any]) -> None:
    record = dict(record)
    record["status"] = status
    record["finished_at_utc"] = datetime.now(UTC).isoformat()
    record["result_summary"] = results
    write_json(run_dir / "metadata.json", record)
