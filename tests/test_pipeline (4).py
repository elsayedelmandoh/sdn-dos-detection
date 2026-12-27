"""Fast checks for the data path, the metrics and the encryption helper."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sdn_dos.data import SDN_COLUMNS, load_sdn, sdn_feature_columns
from sdn_dos.evaluate import binary_metrics
from sdn_dos.features import make_pipeline
from sdn_dos.models import build_estimators
from sdn_dos.secure import decrypt_file, encrypt_file, generate_key


def _toy_frame(rows: int = 40) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    frame = {column: rng.integers(0, 100, rows) for column in SDN_COLUMNS if column != "label"}
    frame["label"] = [0, 1] * (rows // 2)
    frame["A1"] = 0
    frame["A2"] = 0
    return pd.DataFrame(frame)


def test_load_sdn_drops_incomplete_rows(tmp_path):
    frame = _toy_frame()
    frame.loc[3, "bytecount"] = np.nan
    path = tmp_path / "flows.csv"
    frame.to_csv(path, index=False)
    x, y, report = load_sdn(path)
    assert len(x) == len(frame) - 1
    assert report["rows_dropped"] == 1
    assert set(y.unique()) == {0, 1}


def test_feature_sets_drop_identifiers():
    frame = _toy_frame()
    x, _, _ = load_sdn_frame(frame)
    assert "src" in sdn_feature_columns(x, "all")
    assert "src" not in sdn_feature_columns(x, "flow_statistics")
    assert "A1" not in sdn_feature_columns(x, "all")


def load_sdn_frame(frame: pd.DataFrame):
    label = frame.pop("label")
    return frame, label, {}


def test_binary_metrics_perfect_scores():
    y_true = np.array([0, 0, 1, 1])
    metrics = binary_metrics(y_true, np.array([0.01, 0.02, 0.98, 0.99]))
    assert metrics["accuracy"] == 1.0
    assert metrics["false_positives"] == 0
    assert metrics["true_positives"] == 2


def test_pipeline_trains_and_predicts():
    frame = _toy_frame(120)
    label = frame.pop("label")
    pipeline = make_pipeline(build_estimators(seed=0)["decision_tree"], frame)
    pipeline.fit(frame, label)
    scores = pipeline.predict_proba(frame)[:, 1]
    assert scores.shape == (len(frame),)
    assert ((scores >= 0) & (scores <= 1)).all()


def test_fernet_round_trip(tmp_path):
    key = generate_key(tmp_path / "alert.key")
    source = tmp_path / "alerts.csv"
    source.write_text("flow,dos_probability\n1,0.99\n")
    encrypt_file(source, tmp_path / "alerts.csv.enc", key)
    assert b"0.99" not in (tmp_path / "alerts.csv.enc").read_bytes()
    decrypt_file(tmp_path / "alerts.csv.enc", tmp_path / "back.csv", key)
    assert (tmp_path / "back.csv").read_text() == source.read_text()
