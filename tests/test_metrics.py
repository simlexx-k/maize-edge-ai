from maize_edge_ai.training.metrics import classification_metrics


def test_macro_f1_for_known_confusion_matrix() -> None:
    metrics = classification_metrics(
        y_true=[0, 0, 1, 1, 2, 2],
        y_pred=[0, 1, 1, 1, 2, 0],
        class_names=["rust", "gray_leaf_spot", "leaf_blight"],
    )

    assert metrics["accuracy"] == 4 / 6
    assert metrics["confusion_matrix"] == [[1, 1, 0], [0, 2, 0], [1, 0, 1]]
    assert 0.65 < metrics["macro_f1"] < 0.70
