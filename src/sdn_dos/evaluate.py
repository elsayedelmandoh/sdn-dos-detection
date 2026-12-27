"""Metrics and figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

BENIGN_COLOUR = "#6b8f9b"
ATTACK_COLOUR = "#a8654a"
LINE_COLOURS = ["#2f4858", "#6b8f9b", "#9a8c72", "#a8654a"]

plt.rcParams.update({
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "axes.edgecolor": "#4a4a4a",
    "axes.grid": True,
    "grid.color": "#dcdcdc",
    "grid.linewidth": 0.6,
    "axes.axisbelow": True,
    "figure.facecolor": "white",
})


def binary_metrics(y_true, y_score, threshold: float = 0.5) -> dict:
    """All reported metrics for one threshold."""
    y_true = np.asarray(y_true).astype(int)
    y_score = np.asarray(y_score, dtype=float)
    y_pred = (y_score >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return {
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, y_score)),
        "average_precision": float(average_precision_score(y_true, y_score)),
        "mcc": float(matthews_corrcoef(y_true, y_pred)),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
        "false_positive_rate": float(fp / (fp + tn)) if (fp + tn) else 0.0,
        "false_negative_rate": float(fn / (fn + tp)) if (fn + tp) else 0.0,
        "n_evaluated": int(len(y_true)),
        "n_benign": int((y_true == 0).sum()),
        "n_attack": int((y_true == 1).sum()),
    }


def threshold_table(y_true, y_score, thresholds=None) -> list[dict]:
    """Precision, recall and false-positive rate at a range of thresholds."""
    if thresholds is None:
        thresholds = np.round(np.arange(0.05, 1.0, 0.05), 2)
    rows = []
    for threshold in thresholds:
        metrics = binary_metrics(y_true, y_score, float(threshold))
        rows.append({
            "threshold": float(threshold),
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1": metrics["f1"],
            "false_positive_rate": metrics["false_positive_rate"],
        })
    return rows


def plot_confusion(y_true, y_score, path: str | Path, title: str, threshold: float = 0.5) -> None:
    """Confusion matrix with counts and row-normalised shading."""
    y_pred = (np.asarray(y_score) >= threshold).astype(int)
    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1])
    share = matrix / matrix.sum(axis=1, keepdims=True)
    fig, ax = plt.subplots(figsize=(4.4, 3.8))
    image = ax.imshow(share, cmap="BuGn", vmin=0, vmax=1)
    labels = [["True negative", "False positive"], ["False negative", "True positive"]]
    for i in range(2):
        for j in range(2):
            colour = "white" if share[i, j] > 0.55 else "#22333b"
            ax.text(j, i, f"{labels[i][j]}\n{matrix[i, j]:,}\n({share[i, j] * 100:.2f}%)",
                    ha="center", va="center", color=colour, fontsize=8)
    ax.set_xticks([0, 1], ["Predicted benign", "Predicted DoS"])
    ax.set_yticks([0, 1], ["Benign", "DoS"])
    ax.set_title(title)
    ax.grid(False)
    fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04, label="Share of true class")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_roc_pr(curves: dict, path: str | Path, title: str) -> None:
    """ROC and precision-recall curves for several scored models."""
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.8))
    for index, (name, (y_true, y_score)) in enumerate(curves.items()):
        colour = LINE_COLOURS[index % len(LINE_COLOURS)]
        fpr, tpr, _ = roc_curve(y_true, y_score)
        precision, recall, _ = precision_recall_curve(y_true, y_score)
        axes[0].plot(fpr, tpr, color=colour, linewidth=1.4,
                     label=f"{name} (AUC {roc_auc_score(y_true, y_score):.4f})")
        axes[1].plot(recall, precision, color=colour, linewidth=1.4,
                     label=f"{name} (AP {average_precision_score(y_true, y_score):.4f})")
    axes[0].plot([0, 1], [0, 1], color="#999999", linewidth=0.8, linestyle="--")
    axes[0].set_xlabel("False-positive rate")
    axes[0].set_ylabel("True-positive rate")
    axes[0].set_title("ROC curve")
    axes[1].set_xlabel("Recall")
    axes[1].set_ylabel("Precision")
    axes[1].set_title("Precision-recall curve")
    for ax in axes:
        ax.legend(fontsize=7, frameon=False, loc="lower left" if ax is axes[0] else "lower left")
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_importance(names, values, path: str | Path, title: str, top: int = 15) -> None:
    """Horizontal bar chart of the most important features."""
    order = np.argsort(values)[::-1][:top][::-1]
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    ax.barh([names[i] for i in order], [values[i] for i in order], color=BENIGN_COLOUR, height=0.65)
    ax.set_xlabel("Importance")
    ax.set_title(title)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_threshold_sweep(rows: list[dict], path: str | Path, title: str) -> None:
    """Precision, recall and false-positive rate against the decision threshold."""
    thresholds = [r["threshold"] for r in rows]
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.plot(thresholds, [r["precision"] for r in rows], color=LINE_COLOURS[0], marker="o", markersize=3, label="Precision")
    ax.plot(thresholds, [r["recall"] for r in rows], color=LINE_COLOURS[1], marker="o", markersize=3, label="Recall")
    ax.plot(thresholds, [r["f1"] for r in rows], color=LINE_COLOURS[2], marker="o", markersize=3, label="F1")
    ax.plot(thresholds, [r["false_positive_rate"] for r in rows], color=ATTACK_COLOUR, marker="o", markersize=3, label="False-positive rate")
    ax.set_xlabel("Decision threshold")
    ax.set_ylabel("Score")
    ax.set_ylim(0, 1.02)
    ax.set_title(title)
    ax.legend(fontsize=7, frameon=False)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_class_balance(sdn_counts: dict, nslkdd_train: dict, nslkdd_test: dict, path: str | Path) -> None:
    """Attack share in each dataset and split."""
    panels = [
        ("SDN flow dataset", sdn_counts),
        ("NSL-KDD KDDTrain+", nslkdd_train),
        ("NSL-KDD KDDTest+", nslkdd_test),
    ]
    fig, ax = plt.subplots(figsize=(6.6, 3.4))
    positions = np.arange(len(panels))
    benign = [p[1].get("0", 0) for p in panels]
    attack = [p[1].get("1", 0) for p in panels]
    ax.bar(positions, benign, color=BENIGN_COLOUR, width=0.55, label="Benign")
    ax.bar(positions, attack, bottom=benign, color=ATTACK_COLOUR, width=0.55, label="DoS")
    for position, (name, counts) in zip(positions, panels):
        total = counts.get("0", 0) + counts.get("1", 0)
        share = counts.get("1", 0) / total * 100 if total else 0
        ax.text(position, total * 1.01, f"{total:,} records\nDoS {share:.1f}%", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(positions, [p[0] for p in panels])
    ax.set_ylabel("Records")
    ax.set_ylim(0, max(b + a for b, a in zip(benign, attack)) * 1.22)
    ax.set_title("Class balance")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def plot_split_comparison(rows: list[dict], path: str | Path) -> None:
    """F1 and recall of one model across the four evaluation splits."""
    labels = [r["split_label"] for r in rows]
    positions = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    width = 0.36
    ax.bar(positions - width / 2, [r["f1"] for r in rows], width, color=BENIGN_COLOUR, label="F1")
    ax.bar(positions + width / 2, [r["recall"] for r in rows], width, color=ATTACK_COLOUR, label="Recall")
    for position, row in zip(positions, rows):
        ax.text(position - width / 2, row["f1"] + 0.01, f"{row['f1']:.4f}", ha="center", fontsize=7)
        ax.text(position + width / 2, row["recall"] + 0.01, f"{row['recall']:.4f}", ha="center", fontsize=7)
    ax.set_xticks(positions, labels, fontsize=8)
    ax.set_ylim(0, 1.1)
    ax.set_ylabel("Score")
    ax.set_title("Random forest on four SDN evaluation splits")
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
