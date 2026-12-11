"""Dataset assembly, sampling and evaluation split protocols."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .groups import GROUPS, features_of

DEPTHS = ["1", "2", "3", "5", "8", "all"]


@dataclass
class Dataset:
    meta: pd.DataFrame                    # one row per session (capture, cls, ts, ...)
    X: dict[str, pd.DataFrame]            # depth -> packet-level features (groups B..Z), aligned with meta
    H: pd.DataFrame                       # causal host context (depth independent)
    t_detect: dict[str, np.ndarray]       # depth -> seconds needed to observe the packets
    n_pkts: np.ndarray                    # total packets per session

    def features(self, groups, depth="all") -> pd.DataFrame:
        pkt = [g for g in groups if g != "H"]
        parts = []
        if pkt:
            parts.append(self.X[depth][features_of(pkt)])
        if "H" in groups:
            parts.append(self.H)
        return pd.concat(parts, axis=1) if len(parts) > 1 else parts[0]

    def subset(self, idx) -> "Dataset":
        idx = np.asarray(idx)
        return Dataset(self.meta.iloc[idx].reset_index(drop=True),
                       {d: x.iloc[idx].reset_index(drop=True) for d, x in self.X.items()},
                       self.H.iloc[idx].reset_index(drop=True),
                       {d: t[idx] for d, t in self.t_detect.items()}, self.n_pkts[idx])


def load(root="data/processed/iot23", captures=None, cap_per_class=20000, min_class=200, seed=0,
         drop_classes=("Other",), merge_k=None, merge_t=60.0) -> Dataset:
    """Load processed captures, cap each (capture, class) at ``cap_per_class`` sessions.

    The cap mirrors the base paper's "max 10 000 samples per attack" and keeps
    massive port-scan captures from dominating. ``merge_k`` applies the base
    paper's session merging (same 5-tuple, gap <= ``merge_t``; keep first k).
    """
    from .features import merge_sessions
    root = Path(root)
    rng = np.random.default_rng(seed)
    metas, Xs, Hs = [], {d: [] for d in DEPTHS}, []
    for cdir in sorted(p for p in root.iterdir() if (p / "stats.json").exists()):
        if captures and cdir.name not in captures:
            continue
        meta = pd.read_parquet(cdir / "meta.parquet")
        allowed = merge_sessions(meta, merge_t, merge_k) if merge_k else np.ones(len(meta), bool)
        sel = []
        for _, g in meta[allowed].groupby("cls", sort=False):
            ix = g.index.to_numpy()
            if len(ix) > cap_per_class:
                ix = np.sort(rng.choice(ix, cap_per_class, replace=False))
            sel.append(ix)
        sel = np.sort(np.concatenate(sel))
        metas.append(meta.iloc[sel].reset_index(drop=True))
        for d in DEPTHS:
            Xs[d].append(pd.read_parquet(cdir / f"features_n{d}.parquet").iloc[sel].reset_index(drop=True))
        Hs.append(pd.read_parquet(cdir / "host.parquet").iloc[sel].reset_index(drop=True))
    meta = pd.concat(metas, ignore_index=True)
    X = {d: pd.concat(v, ignore_index=True) for d, v in Xs.items()}
    H = pd.concat(Hs, ignore_index=True)
    counts = meta["cls"].value_counts()
    keep = meta["cls"].map(counts).ge(min_class).to_numpy() & ~meta["cls"].isin(drop_classes).to_numpy()
    idx = np.flatnonzero(keep)
    ds = Dataset(meta, {d: x for d, x in X.items()}, H,
                 {d: X[d]["t_detect"].to_numpy(np.float64) for d in DEPTHS}, X["all"]["n_used"].to_numpy())
    return ds.subset(idx)


# ----------------------------------------------------------------------------- split protocols

def random_split(meta: pd.DataFrame, test=0.3, seed=0):
    """Base-paper protocol: stratified random 70/30 split of sessions."""
    from sklearn.model_selection import train_test_split
    idx = np.arange(len(meta))
    tr, te = train_test_split(idx, test_size=test, stratify=meta["cls"], random_state=seed)
    return np.sort(tr), np.sort(te)


def temporal_split(meta: pd.DataFrame, test=0.3):
    """Leakage-aware: within every (capture, class) the latest 30% of sessions form the test set.

    Every test session starts after every training session of the same capture
    and class, so near-duplicate bursts cannot straddle the split.
    """
    tr, te = [], []
    for _, g in meta.groupby(["capture", "cls"], sort=False):
        g = g.sort_values("ts")
        cut = int(round(len(g) * (1 - test)))
        tr.append(g.index[:cut].to_numpy())
        te.append(g.index[cut:].to_numpy())
    return np.sort(np.concatenate(tr)), np.sort(np.concatenate(te))


def loco_folds(meta: pd.DataFrame, col="capture"):
    """Leave-one-group-out folds (unseen capture / device / malware family) for binary detection."""
    v = meta[col].to_numpy()
    for g in sorted(np.unique(v)):
        yield g, np.flatnonzero(v != g), np.flatnonzero(v == g)


def duplicate_rate(Xtr: pd.DataFrame, Xte: pd.DataFrame) -> float:
    """Fraction of test rows whose exact feature vector also occurs in training."""
    h_tr = set(pd.util.hash_pandas_object(Xtr.round(6), index=False).to_numpy().tolist())
    h_te = pd.util.hash_pandas_object(Xte.round(6), index=False).to_numpy()
    return float(np.mean([h in h_tr for h in h_te]))


def save_json(obj, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=2, default=float))
