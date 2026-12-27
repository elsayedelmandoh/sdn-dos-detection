"""The model zoo: four classifiers of increasing capacity."""

from __future__ import annotations

from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

MODEL_NAMES = ["logistic_regression", "decision_tree", "random_forest", "hist_gradient_boosting"]


def build_estimators(seed: int = 42, n_jobs: int = -1) -> dict:
    """Return the untrained estimators keyed by name."""
    return {
        "logistic_regression": LogisticRegression(
            max_iter=3000, class_weight="balanced", random_state=seed,
        ),
        "decision_tree": DecisionTreeClassifier(
            max_depth=14, min_samples_leaf=5, class_weight="balanced", random_state=seed,
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=200, min_samples_leaf=2, class_weight="balanced_subsample",
            n_jobs=n_jobs, random_state=seed,
        ),
        "hist_gradient_boosting": HistGradientBoostingClassifier(
            max_iter=250, learning_rate=0.1, random_state=seed,
        ),
    }


def scaled_models() -> set[str]:
    """Models that need standardised inputs."""
    return {"logistic_regression"}
