"""Column typing and preprocessing."""

from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


def split_column_types(x: pd.DataFrame) -> tuple[list[str], list[str]]:
    """Split columns into numeric and categorical groups."""
    categorical = [c for c in x.columns if not pd.api.types.is_numeric_dtype(x[c])]
    numeric = [c for c in x.columns if c not in categorical]
    return numeric, categorical


def make_preprocessor(x: pd.DataFrame, scale: bool = False) -> ColumnTransformer:
    """Build the transformer that turns a raw feature frame into a model matrix."""
    numeric, categorical = split_column_types(x)
    numeric_step = StandardScaler() if scale else "passthrough"
    transformers = [("numeric", numeric_step, numeric)]
    if categorical:
        transformers.append(("categorical", OneHotEncoder(handle_unknown="ignore"), categorical))
    return ColumnTransformer(transformers, remainder="drop")


def make_pipeline(estimator, x: pd.DataFrame, scale: bool = False) -> Pipeline:
    """Pair an estimator with the matching preprocessing."""
    return Pipeline([("preprocess", make_preprocessor(x, scale=scale)), ("model", estimator)])
