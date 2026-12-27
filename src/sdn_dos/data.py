"""Dataset loading, validation and splitting.

Two datasets are supported:

* ``sdn``    - the OpenFlow flow-statistics dataset shipped in ``dataset/`` (23
  numeric flow features plus a binary label: 0 benign, 1 denial of service).
* ``nslkdd`` - NSL-KDD (KDDTrain+ / KDDTest+), a free public benchmark with the
  standard unseen-attack test split. Only normal and DoS records are kept.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, train_test_split

ROOT = Path(__file__).resolve().parents[2]
SDN_LABEL = "label"

# Columns that identify a flow, a host or a switch rather than describe traffic.
SDN_IDENTIFIER_COLUMNS = ["dt", "switch", "src", "dst", "Pairflow"]
# Constant in this dataset: they carry no signal.
SDN_CONSTANT_COLUMNS = ["A1", "A2"]

SDN_COLUMNS = [
    "dt", "switch", "src", "dst", "pktcount", "bytecount", "dur", "dur_nsec",
    "tot_dur", "flows", "packetins", "pktperflow", "byteperflow", "pktrate",
    "Pairflow", "Protocol", "port_no", "tx_bytes", "rx_bytes", "tx_kbps",
    "rx_kbps", "A1", "A2", "tot_kbps", "label",
]

NSLKDD_COLUMNS = [
    "duration", "protocol_type", "service", "flag", "src_bytes", "dst_bytes",
    "land", "wrong_fragment", "urgent", "hot", "num_failed_logins",
    "logged_in", "num_compromised", "root_shell", "su_attempted",
    "num_root", "num_file_creations", "num_shells", "num_access_files",
    "num_outbound_cmds", "is_host_login", "is_guest_login", "count",
    "srv_count", "serror_rate", "srv_serror_rate", "rerror_rate",
    "srv_rerror_rate", "same_srv_rate", "diff_srv_rate", "srv_diff_host_rate",
    "dst_host_count", "dst_host_srv_count", "dst_host_same_srv_rate",
    "dst_host_diff_srv_rate", "dst_host_same_src_port_rate",
    "dst_host_srv_diff_host_rate", "dst_host_serror_rate",
    "dst_host_srv_serror_rate", "dst_host_rerror_rate",
    "dst_host_srv_rerror_rate", "label", "difficulty",
]

NSLKDD_CATEGORICAL = ["protocol_type", "service", "flag"]

# DoS attack types in the KDD label set.
NSLKDD_DOS_TYPES = {
    "back", "land", "neptune", "pod", "smurf", "teardrop",
    "mailbomb", "apache2", "processtable", "udpstorm", "worm",
}


def _display_path(path: str | Path) -> str:
    """Path relative to the repository root when the file lives inside it."""
    resolved = Path(path).resolve()
    try:
        return str(resolved.relative_to(ROOT))
    except ValueError:
        return str(resolved)


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_sdn(path: str | Path) -> tuple[pd.DataFrame, pd.Series, dict]:
    """Load the SDN flow dataset.

    Returns the feature frame, the binary label series and a report that records
    every row the cleaning step removed.
    """
    raw = pd.read_csv(path)
    report: dict = {
        "path": _display_path(path),
        "sha256": sha256_file(path),
        "rows_read": int(len(raw)),
        "columns_read": int(raw.shape[1]),
        "missing_columns": sorted(set(SDN_COLUMNS) - set(raw.columns)),
        "null_cells": int(raw.isna().sum().sum()),
        "null_rows": int(raw.isna().any(axis=1).sum()),
        "label_counts_read": {str(k): int(v) for k, v in raw[SDN_LABEL].value_counts().items()},
        "constant_columns": [c for c in SDN_CONSTANT_COLUMNS if raw[c].nunique(dropna=False) == 1],
        "unique_sources": int(raw["src"].nunique()),
        "unique_destinations": int(raw["dst"].nunique()),
        "unique_switches": int(raw["switch"].nunique()),
    }
    if report["missing_columns"]:
        raise ValueError(f"missing columns in {path}: {report['missing_columns']}")

    frame = raw.dropna().copy().reset_index(drop=True)
    report["rows_after_cleaning"] = int(len(frame))
    report["rows_dropped"] = int(len(raw) - len(frame))

    label = frame.pop(SDN_LABEL).astype(int).reset_index(drop=True)
    if not set(label.unique()) <= {0, 1}:
        raise ValueError("label column is not binary")
    report["label_counts_clean"] = {str(k): int(v) for k, v in label.value_counts().sort_index().items()}
    return frame, label, report


def load_nslkdd(train_path: str | Path, test_path: str | Path) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series, dict]:
    """Load NSL-KDD train and test files, keeping normal and DoS records only."""
    train_raw = pd.read_csv(train_path, names=NSLKDD_COLUMNS)
    test_raw = pd.read_csv(test_path, names=NSLKDD_COLUMNS)
    report: dict = {
        "train_path": _display_path(train_path),
        "test_path": _display_path(test_path),
        "train_sha256": sha256_file(train_path),
        "test_sha256": sha256_file(test_path),
        "train_rows_read": int(len(train_raw)),
        "test_rows_read": int(len(test_raw)),
    }

    def _binary(frame: pd.DataFrame, name: str) -> pd.DataFrame:
        labels = frame["label"].astype(str).str.strip().str.rstrip(".")
        keep = labels.isin(NSLKDD_DOS_TYPES | {"normal"})
        dropped = labels[~keep].value_counts()
        report[f"{name}_dropped_non_dos_rows"] = int((~keep).sum())
        report[f"{name}_dropped_non_dos_types"] = {str(k): int(v) for k, v in dropped.items()}
        kept = frame[keep].copy()
        kept["label"] = (labels[keep] != "normal").astype(int)
        return kept

    train = _binary(train_raw, "train")
    test = _binary(test_raw, "test")
    report["train_label_counts"] = {str(k): int(v) for k, v in train["label"].value_counts().sort_index().items()}
    report["test_label_counts"] = {str(k): int(v) for k, v in test["label"].value_counts().sort_index().items()}

    feature_columns = [c for c in NSLKDD_COLUMNS if c not in {"label", "difficulty"}]
    x_train = train[feature_columns].reset_index(drop=True)
    y_train = train["label"].astype(int).reset_index(drop=True)
    x_test = test[feature_columns].reset_index(drop=True)
    y_test = test["label"].astype(int).reset_index(drop=True)
    return x_train, y_train, x_test, y_test, report


def sdn_feature_columns(x: pd.DataFrame, feature_set: str) -> list[str]:
    """Return the columns used by a named feature set."""
    drop = set(SDN_CONSTANT_COLUMNS)
    if feature_set == "flow_statistics":
        drop |= set(SDN_IDENTIFIER_COLUMNS)
    elif feature_set != "all":
        raise ValueError(f"unknown feature set: {feature_set}")
    return [c for c in x.columns if c not in drop]


def stratified_split(x, y, test_size: float = 0.2, seed: int = 42):
    """Random split that keeps the attack/benign ratio in both halves."""
    return train_test_split(x, y, test_size=test_size, stratify=y, random_state=seed)


def unseen_host_split(x, y, groups, test_size: float = 0.2, seed: int = 42):
    """Split so that no source host in the test half appears in training."""
    groups = pd.Series(groups).reset_index(drop=True)
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    train_idx, test_idx = next(splitter.split(x, y, groups=groups))
    return (
        x.iloc[train_idx], x.iloc[test_idx],
        y.iloc[train_idx], y.iloc[test_idx],
        {"train_hosts": sorted(int(v) for v in groups.iloc[train_idx].unique()),
         "test_hosts": sorted(int(v) for v in groups.iloc[test_idx].unique())},
    )


def time_ordered_split(x, y, order_key, test_size: float = 0.2):
    """Split by the flow timestamp: the last 20% of the capture is the test set."""
    key = pd.Series(list(order_key)).reset_index(drop=True)
    order = key.sort_values(kind="mergesort").index
    x = x.loc[order]
    y = y.loc[order]
    cut = int(len(x) * (1 - test_size))
    return x.iloc[:cut], x.iloc[cut:], y.iloc[:cut], y.iloc[cut:], {
        "train_dt_range": [int(key.iloc[order[0]]), int(key.iloc[order[cut - 1]])],
        "test_dt_range": [int(key.iloc[order[cut]]), int(key.iloc[order[-1]])],
    }
