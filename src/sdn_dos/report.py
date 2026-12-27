"""Turn the stored metrics and predictions into the tables and figures in docs/.

    python -m sdn_dos.report

Reads docs/results/metrics.json and docs/results/predictions/*.npz, writes
docs/results/leaderboard.csv and the figures in docs/images/.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .evaluate import (
    binary_metrics,
    plot_class_balance,
    plot_confusion,
    plot_importance,
    plot_roc_pr,
    plot_split_comparison,
    plot_threshold_sweep,
)

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "docs" / "results"
IMAGES_DIR = ROOT / "docs" / "images"
MODELS_DIR = ROOT / "models"

SPLIT_LABELS = {
    "sdn-random-all": "Random split\nall features",
    "sdn-random-stats": "Random split\nflow statistics",
    "sdn-unseen-host": "Unseen source host\nflow statistics",
    "sdn-time-ordered": "Time-ordered\nflow statistics",
}


def _load_predictions(experiment: str, model: str) -> tuple[np.ndarray, np.ndarray]:
    data = np.load(RESULTS_DIR / "predictions" / f"{experiment}__{model}.npz")
    return data["y_true"], data["y_score"]


def main() -> None:
    metrics = json.loads((RESULTS_DIR / "metrics.json").read_text())
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    experiments = metrics["experiments"]

    rows = []
    for experiment, entry in experiments.items():
        for model, values in entry["models"].items():
            rows.append({
                "experiment": experiment,
                "split": entry["split"]["kind"],
                "feature_set": entry["split"].get("feature_set", "all"),
                "model": model,
                "accuracy": values["accuracy"],
                "precision": values["precision"],
                "recall": values["recall"],
                "f1": values["f1"],
                "roc_auc": values["roc_auc"],
                "average_precision": values["average_precision"],
                "mcc": values["mcc"],
                "false_positive_rate": values["false_positive_rate"],
                "false_negative_rate": values["false_negative_rate"],
                "n_train": entry["split"]["n_train"],
                "n_test": values["n_evaluated"],
                "fit_seconds": values["fit_seconds"],
            })
    leaderboard = pd.DataFrame(rows).sort_values(["experiment", "f1"], ascending=[True, False])
    leaderboard.to_csv(RESULTS_DIR / "leaderboard.csv", index=False, float_format="%.6f")
    print(leaderboard[["experiment", "model", "accuracy", "f1", "roc_auc"]].to_string(index=False))

    sdn_data = experiments["sdn-random-stats"]["data"]
    plot_class_balance(
        sdn_data["label_counts_clean"],
        experiments["nslkdd"]["data"]["train_label_counts"],
        experiments["nslkdd"]["data"]["test_label_counts"],
        IMAGES_DIR / "class-balance.png",
    )

    # SDN: confusion, curves, importance for the flow-statistics random forest.
    y_true, y_score = _load_predictions("sdn-random-stats", "random_forest")
    plot_confusion(y_true, y_score, IMAGES_DIR / "confusion-sdn-flow-statistics.png",
                   "Random forest, random split, flow statistics")
    curves = {model: _load_predictions("sdn-random-stats", model)
              for model in experiments["sdn-random-stats"]["models"]}
    plot_roc_pr(curves, IMAGES_DIR / "roc-pr-sdn-flow-statistics.png",
                "SDN flow dataset, random split, flow-statistics features")

    bundle = joblib.load(MODELS_DIR / "sdn-random-stats__random_forest.joblib")
    forest = bundle["pipeline"].named_steps["model"]
    plot_importance(bundle["features"], forest.feature_importances_,
                    IMAGES_DIR / "feature-importance-sdn-random-forest.png",
                    "Random forest feature importance (flow statistics)")

    sweep_rows = [row for row in metrics["threshold_sweep"] if row.get("dataset", "sdn-random-stats") == "sdn-random-stats"]
    if sweep_rows:
        plot_threshold_sweep(sweep_rows, IMAGES_DIR / "threshold-sweep-sdn-flow-statistics.png",
                             "Operating point, SDN flow-statistics random forest")

    split_rows = []
    for experiment in ["sdn-random-all", "sdn-random-stats", "sdn-unseen-host", "sdn-time-ordered"]:
        if experiment in experiments and "random_forest" in experiments[experiment]["models"]:
            values = experiments[experiment]["models"]["random_forest"]
            split_rows.append({"split_label": SPLIT_LABELS[experiment],
                               "f1": values["f1"], "recall": values["recall"]})
    if split_rows:
        plot_split_comparison(split_rows, IMAGES_DIR / "split-comparison-random-forest.png")

    # NSL-KDD: best model by F1 gets the confusion matrix.
    nsl_models = experiments["nslkdd"]["models"]
    best = max(nsl_models.items(), key=lambda item: item[1]["f1"])[0]
    y_true, y_score = _load_predictions("nslkdd", best)
    plot_confusion(y_true, y_score, IMAGES_DIR / "confusion-nslkdd.png",
                   f"NSL-KDD official split, {best.replace('_', ' ')}")
    curves = {model: _load_predictions("nslkdd", model) for model in nsl_models}
    plot_roc_pr(curves, IMAGES_DIR / "roc-pr-nslkdd.png", "NSL-KDD, KDDTrain+ to KDDTest+")

    nsl_sweep = [row for row in metrics.get("threshold_sweep", []) if row.get("dataset") == "nslkdd"]
    if nsl_sweep:
        plot_threshold_sweep(nsl_sweep, IMAGES_DIR / "threshold-sweep-nslkdd.png",
                             "Operating point, NSL-KDD random forest")

    print(f"\nfigures written to {IMAGES_DIR}")


if __name__ == "__main__":
    main()
