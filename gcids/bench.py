"""Efficiency benchmark (run alone on an idle machine): training time, peak memory, model
size and inference latency of the base-paper models, the monolithic model and GroupCascade.

    python -m gcids.bench --dataset iot23
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
import tracemalloc
from pathlib import Path

import numpy as np
import psutil

from .cascade import CostModel, GroupCascade
from .data import load, save_json, temporal_split
from .groups import ALL_GROUPS, PAPER_GROUPS
from .models import make


def _lat(fn, X, reps=3):
    best = np.inf
    for _ in range(reps):
        t = time.perf_counter()
        fn(X)
        best = min(best, time.perf_counter() - t)
    return best / len(X) * 1e6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="iot23")
    a = ap.parse_args()
    cap, mc = (5000, 100) if a.dataset == "medbiot" else (20000, 200)
    ds = load(f"data/processed/{a.dataset}", cap_per_class=cap, min_class=mc)
    y = ds.meta["cls"].to_numpy()
    tr, te = temporal_split(ds.meta)
    dtr, dte = ds.subset(tr), ds.subset(te)
    cost = CostModel.from_json(json.loads(Path("results/costs.json").read_text()))
    proc = psutil.Process()
    rows = []

    def measure(name, fit, predict_batch, predict_one, size_kb, Xte_for_lat):
        tracemalloc.start()
        rss0 = proc.memory_info().rss
        t = time.perf_counter()
        fit()
        t_fit = time.perf_counter() - t
        peak_py = tracemalloc.get_traced_memory()[1] / 2**20
        tracemalloc.stop()
        rss = (proc.memory_info().rss - rss0) / 2**20
        batch = _lat(predict_batch, Xte_for_lat)
        n1 = min(300, len(Xte_for_lat))
        t = time.perf_counter()
        for i in range(n1):
            predict_one(i)
        single = (time.perf_counter() - t) / n1 * 1e6
        rows.append({"method": name, "train_s": t_fit, "peak_py_mb": peak_py, "rss_delta_mb": max(rss, 0.0),
                     "size_kb": size_kb(), "lat_batch_us": batch, "lat_single_us": single})
        print(rows[-1], flush=True)

    for name, groups, model in (("Paper: RF", PAPER_GROUPS, "RF"), ("Paper: XGB", PAPER_GROUPS, "XGB"),
                                ("All groups: XGB", ALL_GROUPS, "XGB")):
        Xtr = dtr.features(groups).to_numpy(np.float32)
        Xte = dte.features(groups).to_numpy(np.float32)
        m = make(model, 0)
        if model == "RF":  # single-sample prediction with a thread pool measures thread start-up, not the model
            pass
        measure(name, lambda: m.fit(Xtr, y[tr]),
                lambda X: m.predict_proba(X), lambda i: m.est.predict_proba(Xte[i:i + 1]),
                lambda: len(pickle.dumps(m.est)) / 1024, Xte[:5000])
        if model == "RF":
            m.est.set_params(n_jobs=1)
            rows[-1]["lat_single_us"] = _lat(lambda X: [m.est.predict_proba(X[i:i + 1]) for i in range(len(X))],
                                             Xte[:300], 1)
    gc = GroupCascade(cost, seed=0)
    holder = {}

    def fit_gc():
        holder["gc"] = gc.fit(dtr, y[tr], log=lambda *_: None)

    sub = dte.subset(np.arange(min(5000, len(te))))
    measure("GroupCascade", fit_gc, lambda _X: gc.predict(sub),
            lambda i: [s.model.est.predict_proba(sub.features(s.groups, s.depth).to_numpy(np.float32)[i:i + 1])
                       for s in gc.stages[:1]],
            gc.size_kb, np.zeros(len(sub.meta)))
    rows[-1]["note"] = "single-sample = first stage only (where most flows exit); batch = full cascade"
    rows[-1]["stages"] = gc.describe()
    out = Path("results") / a.dataset / "bench_efficiency.json"
    save_json(rows, out)
    print(json.dumps(rows, indent=2, default=float))


if __name__ == "__main__":
    main()
