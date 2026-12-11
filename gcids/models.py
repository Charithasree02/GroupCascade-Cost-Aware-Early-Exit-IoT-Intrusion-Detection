"""Classifier zoo (base-paper models DT/RF/KNN/XGB + an MLP deep baseline) and metrics."""
from __future__ import annotations

import pickle
import time

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

MODELS = ["DT", "RF", "KNN", "XGB", "MLP"]


class Encoded:
    """Wraps a classifier so string labels work for every model (incl. XGBoost)."""

    def __init__(self, est):
        self.est = est
        self.le = LabelEncoder()

    def fit(self, X, y):
        yy = self.le.fit_transform(y)
        self.est.fit(np.asarray(X, np.float32), yy)
        self.classes_ = self.le.classes_
        return self

    def predict_proba(self, X):
        return self.est.predict_proba(np.asarray(X, np.float32))

    def predict(self, X):
        return self.le.inverse_transform(np.argmax(self.predict_proba(X), axis=1))


def make(name: str, seed: int = 0, light: bool = False):
    if name == "DT":
        est = DecisionTreeClassifier(random_state=seed)
    elif name == "RF":
        est = RandomForestClassifier(n_estimators=50 if light else 100, n_jobs=-1, random_state=seed)
    elif name == "KNN":
        # the paper z-scores all features (Eq. 6); distance-based KNN needs it
        est = make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5, n_jobs=-1))
    elif name == "XGB":
        est = XGBClassifier(n_estimators=60 if light else 200, max_depth=5 if light else 6, learning_rate=0.2 if light else 0.1,
                            tree_method="hist", n_jobs=8, random_state=seed, verbosity=0)
    elif name == "MLP":
        est = make_pipeline(StandardScaler(), MLPClassifier(hidden_layer_sizes=(128, 64), max_iter=200,
                                                            early_stopping=True, random_state=seed))
    else:
        raise ValueError(name)
    return Encoded(est)


def metrics(y_true, y_pred, positive_benign="Benign") -> dict:
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    out = {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision_w": precision_score(y_true, y_pred, average="weighted", zero_division=0),
        "recall_w": recall_score(y_true, y_pred, average="weighted", zero_division=0),
        "f1_w": f1_score(y_true, y_pred, average="weighted", zero_division=0),
        "f1_macro": f1_score(y_true, y_pred, average="macro", zero_division=0),
    }
    mal_t = y_true != positive_benign
    mal_p = y_pred != positive_benign
    out["detection_rate"] = float(mal_p[mal_t].mean()) if mal_t.any() else float("nan")
    out["fpr"] = float(mal_p[~mal_t].mean()) if (~mal_t).any() else float("nan")
    return out


def per_class_f1(y_true, y_pred) -> dict:
    labels = sorted(set(np.asarray(y_true)))
    f = f1_score(y_true, y_pred, labels=labels, average=None, zero_division=0)
    return dict(zip(labels, map(float, f)))


def model_size_kb(model) -> float:
    return len(pickle.dumps(model.est)) / 1024


def latency_us(model, X, n=2000, single=200) -> tuple[float, float]:
    """(batched us/sample, single-sample us) inference latency."""
    Xb = np.asarray(X[:n], np.float32)
    t = time.perf_counter()
    model.predict_proba(Xb)
    batch = (time.perf_counter() - t) / len(Xb) * 1e6
    t = time.perf_counter()
    for i in range(min(single, len(Xb))):
        model.predict_proba(Xb[i:i + 1])
    one = (time.perf_counter() - t) / min(single, len(Xb)) * 1e6
    return batch, one
