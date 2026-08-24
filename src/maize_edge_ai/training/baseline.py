from __future__ import annotations

import copy
import random
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from maize_edge_ai.config import load_toml
from maize_edge_ai.io import read_csv, write_csv, write_json
from maize_edge_ai.training.metrics import (
    bootstrap_domain_delta,
    bootstrap_macro_f1,
    classification_metrics,
)
from maize_edge_ai.training.registry import create_run, finish_run


def _require_training_dependencies() -> tuple[Any, Any, Any]:
    try:
        import torch
        import torchvision
        from torchvision import transforms
    except ImportError as error:
        raise RuntimeError(
            "Install training dependencies with `python -m pip install -e '.[train]'`"
        ) from error
    return torch, torchvision, transforms


def _require_frozen_manifest(path: Path, allow_draft: bool = False) -> None:
    if not path.exists():
        raise FileNotFoundError(path)
    rows = read_csv(path)
    statuses = {row.get("split_status", "") for row in rows}
    if not rows:
        raise RuntimeError(f"Manifest is empty: {path}")
    if not allow_draft and any(not status.startswith("frozen") for status in statuses):
        raise RuntimeError(
            f"Refusing non-frozen manifest {path}. Resolve validation blockers and freeze "
            "splits first."
        )


class ManifestDataset:
    def __init__(
        self,
        project_root: Path,
        manifest_path: Path,
        classes: list[str],
        transform: Any,
    ) -> None:
        self.project_root = project_root
        self.class_to_index = {name: index for index, name in enumerate(classes)}
        self.rows = [
            row
            for row in read_csv(manifest_path)
            if row["normalized_label"] in self.class_to_index and row["usable"].lower() == "true"
        ]
        self.transform = transform

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, index: int) -> tuple[Any, int, str]:
        row = self.rows[index]
        with Image.open(self.project_root / row["source_path"]) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            tensor = self.transform(image)
        return tensor, self.class_to_index[row["normalized_label"]], row["image_id"]


def _seed_everything(torch: Any, seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def _build_transforms(transforms: Any, config: dict[str, Any]) -> tuple[Any, Any]:
    size = config["model"]["input_size"]
    augmentation = config["augmentation"]
    normalize = transforms.Normalize(
        mean=(0.485, 0.456, 0.406),
        std=(0.229, 0.224, 0.225),
    )
    train_transform = transforms.Compose(
        [
            transforms.RandomResizedCrop(size, scale=(0.8, 1.0)),
            transforms.RandomHorizontalFlip(augmentation["horizontal_flip_probability"]),
            transforms.RandomRotation(augmentation["rotation_degrees"]),
            transforms.ColorJitter(
                brightness=augmentation["brightness"],
                contrast=augmentation["contrast"],
                saturation=augmentation["saturation"],
            ),
            transforms.ToTensor(),
            normalize,
        ]
    )
    eval_transform = transforms.Compose(
        [
            transforms.Resize(round(size * 256 / 224)),
            transforms.CenterCrop(size),
            transforms.ToTensor(),
            normalize,
        ]
    )
    return train_transform, eval_transform


def _make_model(torchvision: Any, classes: int, pretrained: bool) -> Any:
    weights = torchvision.models.MobileNet_V3_Small_Weights.DEFAULT if pretrained else None
    model = torchvision.models.mobilenet_v3_small(weights=weights)
    input_features = model.classifier[-1].in_features
    # Preserve torchvision's classifier layout and replace only the final linear layer.
    import torch

    model.classifier[-1] = torch.nn.Linear(input_features, classes)
    return model


def _evaluate(
    torch: Any,
    model: Any,
    loader: Any,
    device: Any,
    class_names: list[str],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    model.eval()
    truths: list[int] = []
    predictions: list[int] = []
    prediction_rows: list[dict[str, Any]] = []
    with torch.inference_mode():
        for images, labels, image_ids in loader:
            logits = model(images.to(device))
            probabilities = torch.softmax(logits, dim=1).cpu()
            predicted = probabilities.argmax(dim=1)
            for image_id, truth, prediction, scores in zip(
                image_ids, labels.tolist(), predicted.tolist(), probabilities.tolist(), strict=True
            ):
                truths.append(truth)
                predictions.append(prediction)
                prediction_rows.append(
                    {
                        "image_id": image_id,
                        "true_index": truth,
                        "true_label": class_names[truth],
                        "predicted_index": prediction,
                        "predicted_label": class_names[prediction],
                        "confidence": max(scores),
                        **{
                            f"probability_{name}": scores[index]
                            for index, name in enumerate(class_names)
                        },
                    }
                )
    return classification_metrics(truths, predictions, class_names), prediction_rows


def _train_phase(
    torch: Any,
    model: Any,
    train_loader: Any,
    val_loader: Any,
    device: Any,
    class_names: list[str],
    learning_rate: float,
    weight_decay: float,
    epochs: int,
    patience: int,
    class_weights: Any,
) -> tuple[Any, list[dict[str, Any]]]:
    parameters = [parameter for parameter in model.parameters() if parameter.requires_grad]
    optimizer = torch.optim.AdamW(parameters, lr=learning_rate, weight_decay=weight_decay)
    criterion = torch.nn.CrossEntropyLoss(weight=class_weights)
    best_state = copy.deepcopy(model.state_dict())
    initial_validation, _ = _evaluate(torch, model, val_loader, device, class_names)
    best_f1 = initial_validation["macro_f1"]
    stale_epochs = 0
    history = []
    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0
        samples = 0
        for images, labels, _ in train_loader:
            images = images.to(device)
            labels = labels.to(device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()
            running_loss += loss.item() * labels.size(0)
            samples += labels.size(0)
        validation, _ = _evaluate(torch, model, val_loader, device, class_names)
        history.append(
            {
                "epoch": epoch,
                "train_loss": running_loss / samples,
                "val_macro_f1": validation["macro_f1"],
                "val_accuracy": validation["accuracy"],
            }
        )
        if validation["macro_f1"] > best_f1:
            best_f1 = validation["macro_f1"]
            best_state = copy.deepcopy(model.state_dict())
            stale_epochs = 0
        else:
            stale_epochs += 1
            if stale_epochs >= patience:
                break
    model.load_state_dict(best_state)
    return model, history


def train_baseline(
    project_root: Path,
    config_path: Path,
    allow_draft: bool = False,
) -> dict[str, Any]:
    torch, torchvision, transforms = _require_training_dependencies()
    config = load_toml(config_path)
    experiment = config["experiment"]
    class_names = list(experiment["classes"])
    paths = {
        name: project_root / experiment[key]
        for name, key in (
            ("train", "train_manifest"),
            ("val", "val_manifest"),
            ("controlled_test", "controlled_test_manifest"),
            ("pilot_test", "pilot_test_manifest"),
        )
    }
    for path in paths.values():
        _require_frozen_manifest(path, allow_draft=allow_draft)

    seed = experiment["seed"]
    _seed_everything(torch, seed)
    run_id, run_dir, run_record = create_run(
        project_root,
        experiment["name"],
        config_path,
        list(paths.values()),
        seed,
    )
    try:
        train_transform, eval_transform = _build_transforms(transforms, config)
        datasets = {
            "train": ManifestDataset(project_root, paths["train"], class_names, train_transform),
            "val": ManifestDataset(project_root, paths["val"], class_names, eval_transform),
            "controlled_test": ManifestDataset(
                project_root, paths["controlled_test"], class_names, eval_transform
            ),
            "pilot_test": ManifestDataset(
                project_root, paths["pilot_test"], class_names, eval_transform
            ),
        }
        loader_options = {
            "batch_size": config["training"]["batch_size"],
            "num_workers": config["training"]["num_workers"],
            "pin_memory": torch.cuda.is_available(),
        }
        loaders = {
            name: torch.utils.data.DataLoader(
                dataset,
                shuffle=name == "train",
                **loader_options,
            )
            for name, dataset in datasets.items()
        }
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model = _make_model(torchvision, len(class_names), config["model"]["pretrained"]).to(device)
        counts = Counter(row["normalized_label"] for row in datasets["train"].rows)
        total = sum(counts.values())
        class_weights = torch.tensor(
            [total / (len(class_names) * counts[name]) for name in class_names],
            dtype=torch.float32,
            device=device,
        )

        for parameter in model.parameters():
            parameter.requires_grad = False
        for parameter in model.classifier.parameters():
            parameter.requires_grad = True
        model, head_history = _train_phase(
            torch,
            model,
            loaders["train"],
            loaders["val"],
            device,
            class_names,
            config["training"]["head_learning_rate"],
            config["training"]["weight_decay"],
            config["training"]["head_epochs"],
            config["training"]["early_stopping_patience"],
            class_weights,
        )

        for parameter in model.parameters():
            parameter.requires_grad = True
        model, finetune_history = _train_phase(
            torch,
            model,
            loaders["train"],
            loaders["val"],
            device,
            class_names,
            config["training"]["finetune_learning_rate"],
            config["training"]["weight_decay"],
            config["training"]["finetune_epochs"],
            config["training"]["early_stopping_patience"],
            class_weights,
        )
        torch.save(
            {"model_state": model.state_dict(), "classes": class_names, "config": config},
            run_dir / "model.pt",
        )
        write_json(
            run_dir / "training_history.json",
            {"head": head_history, "finetune": finetune_history},
        )

        results: dict[str, Any] = {"run_id": run_id, "device": str(device)}
        predictions_by_domain: dict[str, list[dict[str, Any]]] = {}
        for name in ("controlled_test", "pilot_test"):
            metrics, predictions = _evaluate(torch, model, loaders[name], device, class_names)
            predictions_by_domain[name] = predictions
            metrics["macro_f1_95ci"] = bootstrap_macro_f1(
                [int(row["true_index"]) for row in predictions],
                [int(row["predicted_index"]) for row in predictions],
                class_names,
                samples=config["evaluation"]["bootstrap_samples"],
                confidence_level=config["evaluation"]["confidence_level"],
                seed=seed,
            )
            write_json(run_dir / f"metrics_{name}.json", metrics)
            prediction_fields = list(predictions[0]) if predictions else ["image_id"]
            write_csv(run_dir / f"predictions_{name}.csv", predictions, prediction_fields)
            results[name] = metrics
        controlled_predictions = predictions_by_domain["controlled_test"]
        pilot_predictions = predictions_by_domain["pilot_test"]
        domain_delta = bootstrap_domain_delta(
            [int(row["true_index"]) for row in controlled_predictions],
            [int(row["predicted_index"]) for row in controlled_predictions],
            [int(row["true_index"]) for row in pilot_predictions],
            [int(row["predicted_index"]) for row in pilot_predictions],
            class_names,
            samples=config["evaluation"]["bootstrap_samples"],
            confidence_level=config["evaluation"]["confidence_level"],
            seed=seed,
        )
        write_json(run_dir / "domain_delta_controlled_to_pilot.json", domain_delta)
        results["domain_delta_controlled_to_pilot"] = domain_delta
        finish_run(run_dir, run_record, "completed", results)
        return results
    except Exception:
        finish_run(run_dir, run_record, "failed", {})
        raise
