"""Train and evaluate the DoS detectors.

Each experiment is independent so a run can be repeated on its own:

    python -m sdn_dos.train --experiment sdn-random-stats
    python -m sdn_dos.train --experiment sdn-random-all,sdn-unseen-host,sdn-time-ordered
    python -m sdn_dos.train --experiment sdn-cv
    python -m sdn_dos.train --experiment nslkdd

Every result is appended to docs/results/metrics.json together with the split it
was measured on and the fingerprint of the data files it came from.
"""

from __future__ import annotations

import argparse
import json
import platform
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import StratifiedKFold

from .data import (
    load_nslkdd,
    load_sdn,
    sdn_feature_columns,
    stratified_split,
    time_ordered_split,
    unseen_host_split,
)
from .evaluate import binary_metrics, threshold_table
from .features import make_pipeline
from .models import build_estimators, scaled_models

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA = ROOT / "dataset" / "combined_dataset.csv"
DEFAULT_NSL_DIR = ROOT / "data" / "nslkdd"
RESULTS_DIR = ROOT / "docs" / "results"
PREDICTIONS_DIR = RESULTS_DIR / "predictions"
MODELS_DIR = ROOT / "models"

EXPERIMENT_LABELS = {
    "sdn-random-all": "Random split, all 22 features (identifiers included)",
    "sdn-random-stats": "Random split, flow statistics only (identifiers dropped)",
    "sdn-unseen-host": "Unseen source host, flow statistics",
    "sdn-time-ordered": "Time-ordered split, flow statistics",
    "sdn-cv": "5-fold cross-validation, flow statistics",
    "nslkdd": "NSL-KDD official split (KDDTrain+ to KDDTest+)",
}


def _load_metrics() -> dict:
    path = RESULTS_DIR / "metrics.json"
    if path.exists():
        return json.loads(path.read_text())
    return {"experiments": {}, "cross_validation": {}, "environment": {}}


def _save_metrics(metrics: dict) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2, sort_keys=True))


def _fit_and_score(experiment: str, model_name: str, x_train, y_train, x_test, y_test, seed: int, scale: bool):
    estimator = build_estimators(seed=seed)[model_name]
    pipeline = make_pipeline(estimator, x_train, scale=scale)
    started = time.perf_counter()
    pipeline.fit(x_train, y_train)
    fit_seconds = time.perf_counter() - started
    started = time.perf_counter()
    scores = pipeline.predict_proba(x_test)[:, 1]
    predict_seconds = time.perf_counter() - started
    metrics = binary_metrics(y_test, scores)
    metrics["fit_seconds"] = round(fit_seconds, 3)
    metrics["predict_seconds"] = round(predict_seconds, 3)
    metrics["model"] = model_name
    metrics["experiment"] = experiment

    PREDICTIONS_DIR.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        PREDICTIONS_DIR / f"{experiment}__{model_name}.npz",
        y_true=np.asarray(y_test).astype(np.int8),
        y_score=np.asarray(scores, dtype=np.float32),
    )
    return pipeline, metrics


def run_sdn_split(experiment: str, feature_set: str, split: str, models: list[str], args) -> dict:
    full_x, y, report = load_sdn(args.data)
    columns = sdn_feature_columns(full_x, feature_set)
    groups = full_x["src"]
    order_key = full_x["dt"]
    x = full_x[columns]
    split_meta: dict = {"kind": split, "feature_set": feature_set, "features": columns}

    if split == "random":
        x_train, x_test, y_train, y_test = stratified_split(x, y, test_size=args.test_size, seed=args.seed)
    elif split == "unseen-host":
        x_train, x_test, y_train, y_test, host_meta = unseen_host_split(x, y, groups, test_size=args.test_size, seed=args.seed)
        split_meta.update(host_meta)
    elif split == "time-ordered":
        x_train, x_test, y_train, y_test, time_meta = time_ordered_split(x, y, order_key, test_size=args.test_size)
        split_meta.update(time_meta)
    else:
        raise ValueError(split)

    split_meta.update({
        "n_train": int(len(x_train)),
        "n_test": int(len(x_test)),
        "train_label_counts": {str(k): int(v) for k, v in pd.Series(y_train).value_counts().sort_index().items()},
        "test_label_counts": {str(k): int(v) for k, v in pd.Series(y_test).value_counts().sort_index().items()},
    })

    metrics = _load_metrics()
    entry = metrics["experiments"].setdefault(experiment, {"label": EXPERIMENT_LABELS[experiment], "split": split_meta, "models": {}})
    entry["split"] = split_meta
    entry["data"] = report

    for model_name in models:
        pipeline, model_metrics = _fit_and_score(
            experiment, model_name, x_train, y_train, x_test, y_test, args.seed,
            scale=model_name in scaled_models(),
        )
        entry["models"][model_name] = model_metrics
        print(f"{experiment:20s} {model_name:24s} acc={model_metrics['accuracy']:.4f} "
              f"f1={model_metrics['f1']:.4f} auc={model_metrics['roc_auc']:.4f} "
              f"fit={model_metrics['fit_seconds']}s", flush=True)
        if model_name == "random_forest":
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
            joblib.dump({"pipeline": pipeline, "features": columns, "experiment": experiment,
                         "feature_set": feature_set, "trained_on": str(args.data)}, MODELS_DIR / f"{experiment}__random_forest.joblib")
    _save_metrics(metrics)
    return metrics


def run_cv(args) -> dict:
    x, y, report = load_sdn(args.data)
    columns = sdn_feature_columns(x, "flow_statistics")
    x = x[columns]
    metrics = _load_metrics()
    entry = metrics["cross_validation"].setdefault("sdn-cv", {
        "label": EXPERIMENT_LABELS["sdn-cv"],
        "features": columns,
        "folds": args.cv,
        "data": report,
        "models": {},
    })
    splitter = StratifiedKFold(n_splits=args.cv, shuffle=True, random_state=args.seed)
    for model_name in ["decision_tree", "random_forest"]:
        fold_rows = []
        for fold, (train_idx, test_idx) in enumerate(splitter.split(x, y), start=1):
            estimator = build_estimators(seed=args.seed)[model_name]
            pipeline = make_pipeline(estimator, x.iloc[train_idx], scale=model_name in scaled_models())
            pipeline.fit(x.iloc[train_idx], y.iloc[train_idx])
            scores = pipeline.predict_proba(x.iloc[test_idx])[:, 1]
            row = binary_metrics(y.iloc[test_idx], scores)
            row["fold"] = fold
            fold_rows.append(row)
            print(f"cv {model_name} fold {fold}: acc={row['accuracy']:.4f} f1={row['f1']:.4f}", flush=True)
        summary = {}
        for key in ["accuracy", "precision", "recall", "f1", "roc_auc", "average_precision", "mcc", "false_positive_rate"]:
            values = [row[key] for row in fold_rows]
            summary[f"{key}_mean"] = float(np.mean(values))
            summary[f"{key}_std"] = float(np.std(values))
        summary["folds"] = fold_rows
        entry["models"][model_name] = summary
        print(f"cv {model_name}: f1={summary['f1_mean']:.4f} +/- {summary['f1_std']:.4f}", flush=True)
    _save_metrics(metrics)
    return metrics


def run_nslkdd(args) -> dict:
    train_path = Path(args.nsl_train)
    test_path = Path(args.nsl_test)
    x_train, y_train, x_test, y_test, report = load_nslkdd(train_path, test_path)
    metrics = _load_metrics()
    entry = metrics["experiments"].setdefault("nslkdd", {
        "label": EXPERIMENT_LABELS["nslkdd"],
        "split": {"kind": "official", "n_train": int(len(x_train)), "n_test": int(len(x_test)),
                  "features": list(x_train.columns)},
        "models": {},
    })
    entry["data"] = report
    entry["split"]["train_label_counts"] = {str(k): int(v) for k, v in y_train.value_counts().sort_index().items()}
    entry["split"]["test_label_counts"] = {str(k): int(v) for k, v in y_test.value_counts().sort_index().items()}
    for model_name in ["logistic_regression", "decision_tree", "random_forest", "hist_gradient_boosting"]:
        pipeline, model_metrics = _fit_and_score(
            "nslkdd", model_name, x_train, y_train, x_test, y_test, args.seed,
            scale=model_name in scaled_models(),
        )
        entry["models"][model_name] = model_metrics
        print(f"nslkdd {model_name:24s} acc={model_metrics['accuracy']:.4f} f1={model_metrics['f1']:.4f} "
              f"auc={model_metrics['roc_auc']:.4f}", flush=True)
        if model_name == "random_forest":
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
            joblib.dump({"pipeline": pipeline, "features": list(x_train.columns), "experiment": "nslkdd",
                         "feature_set": "all", "trained_on": str(train_path)},
                        MODELS_DIR / "nslkdd__random_forest.joblib")
    _save_metrics(metrics)
    return metrics


def run_threshold_sweep(args) -> None:
    """Operating-point tables for the random forest on both datasets."""
    all_rows = []
    for experiment in ["sdn-random-stats", "nslkdd"]:
        path = PREDICTIONS_DIR / f"{experiment}__random_forest.npz"
        if not path.exists():
            print(f"skipping {experiment}: {path} not found")
            continue
        data = np.load(path)
        rows = threshold_table(data["y_true"], data["y_score"])
        for row in rows:
            row["dataset"] = experiment
        all_rows.extend(rows)
        print(f"threshold sweep for {experiment}: {len(rows)} points")
    if not all_rows:
        raise SystemExit("no predictions found; run the experiments first")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(all_rows).to_csv(RESULTS_DIR / "threshold_sweep.csv", index=False)
    metrics = _load_metrics()
    metrics["threshold_sweep"] = all_rows
    _save_metrics(metrics)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", default="all",
                        help="comma separated: " + ",".join(EXPERIMENT_LABELS) + ",thresholds,all")
    parser.add_argument("--data", default=str(DEFAULT_DATA))
    parser.add_argument("--nsl-train", default=str(DEFAULT_NSL_DIR / "KDDTrain+.txt"))
    parser.add_argument("--nsl-test", default=str(DEFAULT_NSL_DIR / "KDDTest+.txt"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--cv", type=int, default=5)
    args = parser.parse_args()

    requested = [name.strip() for name in args.experiment.split(",") if name.strip()]
    if "all" in requested:
        requested = list(EXPERIMENT_LABELS) + ["thresholds"]

    metrics = _load_metrics()
    metrics["environment"] = {
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "platform": platform.platform(),
    }
    _save_metrics(metrics)

    all_models = ["logistic_regression", "decision_tree", "random_forest", "hist_gradient_boosting"]
    for name in requested:
        if name == "sdn-random-all":
            run_sdn_split(name, "all", "random", all_models, args)
        elif name == "sdn-random-stats":
            run_sdn_split(name, "flow_statistics", "random", all_models, args)
        elif name == "sdn-unseen-host":
            run_sdn_split(name, "flow_statistics", "unseen-host", ["random_forest"], args)
        elif name == "sdn-time-ordered":
            run_sdn_split(name, "flow_statistics", "time-ordered", ["random_forest"], args)
        elif name == "sdn-cv":
            run_cv(args)
        elif name == "nslkdd":
            run_nslkdd(args)
        elif name == "thresholds":
            run_threshold_sweep(args)
        else:
            raise SystemExit(f"unknown experiment: {name}")


if __name__ == "__main__":
    main()
