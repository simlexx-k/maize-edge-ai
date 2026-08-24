from __future__ import annotations

import random
from collections.abc import Sequence
from typing import Any


def classification_metrics(
    y_true: Sequence[int],
    y_pred: Sequence[int],
    class_names: Sequence[str],
) -> dict[str, Any]:
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have equal length")
    classes = len(class_names)
    matrix = [[0 for _ in range(classes)] for _ in range(classes)]
    for truth, prediction in zip(y_true, y_pred, strict=True):
        matrix[truth][prediction] += 1

    per_class = []
    for index, name in enumerate(class_names):
        true_positive = matrix[index][index]
        false_positive = sum(matrix[row][index] for row in range(classes) if row != index)
        false_negative = sum(matrix[index][column] for column in range(classes) if column != index)
        precision = (
            true_positive / (true_positive + false_positive)
            if true_positive + false_positive
            else 0.0
        )
        recall = (
            true_positive / (true_positive + false_negative)
            if true_positive + false_negative
            else 0.0
        )
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_class.append(
            {
                "class": name,
                "support": sum(matrix[index]),
                "precision": precision,
                "recall": recall,
                "f1": f1,
            }
        )

    total = len(y_true)
    correct = sum(matrix[index][index] for index in range(classes))
    return {
        "samples": total,
        "accuracy": correct / total if total else 0.0,
        "macro_precision": sum(item["precision"] for item in per_class) / classes,
        "macro_recall": sum(item["recall"] for item in per_class) / classes,
        "macro_f1": sum(item["f1"] for item in per_class) / classes,
        "per_class": per_class,
        "confusion_matrix": matrix,
        "class_order": list(class_names),
    }


def bootstrap_macro_f1(
    y_true: Sequence[int],
    y_pred: Sequence[int],
    class_names: Sequence[str],
    samples: int = 2000,
    confidence_level: float = 0.95,
    seed: int = 20260823,
) -> dict[str, float]:
    if not y_true:
        return {"lower": 0.0, "upper": 0.0, "confidence_level": confidence_level}
    randomizer = random.Random(seed)
    values = []
    indices = list(range(len(y_true)))
    for _ in range(samples):
        draw = [randomizer.choice(indices) for _ in indices]
        truth = [y_true[index] for index in draw]
        prediction = [y_pred[index] for index in draw]
        values.append(classification_metrics(truth, prediction, class_names)["macro_f1"])
    values.sort()
    tail = (1.0 - confidence_level) / 2.0
    lower_index = max(0, int(tail * samples))
    upper_index = min(samples - 1, int((1.0 - tail) * samples) - 1)
    return {
        "lower": values[lower_index],
        "upper": values[upper_index],
        "confidence_level": confidence_level,
    }


def bootstrap_domain_delta(
    controlled_true: Sequence[int],
    controlled_pred: Sequence[int],
    field_true: Sequence[int],
    field_pred: Sequence[int],
    class_names: Sequence[str],
    samples: int = 2000,
    confidence_level: float = 0.95,
    seed: int = 20260823,
) -> dict[str, float]:
    if not controlled_true or not field_true:
        raise ValueError("Both controlled and field predictions are required")
    randomizer = random.Random(seed)
    controlled_indices = list(range(len(controlled_true)))
    field_indices = list(range(len(field_true)))
    deltas = []
    for _ in range(samples):
        controlled_draw = [randomizer.choice(controlled_indices) for _ in controlled_indices]
        field_draw = [randomizer.choice(field_indices) for _ in field_indices]
        controlled_f1 = classification_metrics(
            [controlled_true[index] for index in controlled_draw],
            [controlled_pred[index] for index in controlled_draw],
            class_names,
        )["macro_f1"]
        field_f1 = classification_metrics(
            [field_true[index] for index in field_draw],
            [field_pred[index] for index in field_draw],
            class_names,
        )["macro_f1"]
        deltas.append(controlled_f1 - field_f1)
    deltas.sort()
    tail = (1.0 - confidence_level) / 2.0
    lower_index = max(0, int(tail * samples))
    upper_index = min(samples - 1, int((1.0 - tail) * samples) - 1)
    point = (
        classification_metrics(controlled_true, controlled_pred, class_names)["macro_f1"]
        - (classification_metrics(field_true, field_pred, class_names)["macro_f1"])
    )
    return {
        "delta_macro_f1": point,
        "lower": deltas[lower_index],
        "upper": deltas[upper_index],
        "confidence_level": confidence_level,
    }
