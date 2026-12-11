"""Budget-matched static baseline, computed consistently on *extraction* cost.

For every (protocol, seed) of E6, take the cascade's CAGS path and pick the best-validation
single (group set, depth) state whose mean extraction cost does not exceed the cascade's test
extraction cost; train it on the same training split and evaluate it on the same test split.
(The in-line baseline of E6 compared against the cascade's total cost including noisy measured
inference time and is superseded by this file.)

    python -m gcids.static_matched --dataset iot23
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from .cascade import CostModel
from .data import load, random_split, temporal_split
from .models import make, metrics
from .report import _extract_us, load_e6, load_e6_details


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="iot23")
    a = ap.parse_args()
    cap, mc = (5000, 100) if a.dataset == "medbiot" else (20000, 200)
    ds = load(f"data/processed/{a.dataset}", cap_per_class=cap, min_class=mc)
    y = ds.meta["cls"].to_numpy()
    res = Path("results") / a.dataset
    e6 = load_e6(res)
    det = load_e6_details(res)
    cost = CostModel.from_json(json.loads(Path("results/costs.json").read_text()))
    rows = []
    for _, r in e6[e6.method == "GroupCascade (ours)"].iterrows():
        prot, seed = r.protocol, int(r.seed)
        budget = _extract_us(r)
        path = det[f"{prot}|{seed}"]["path"]
        tr, te = temporal_split(ds.meta) if prot == "temporal" else random_split(ds.meta, seed=seed)
        dtr, dte = ds.subset(tr), ds.subset(te)
        cands = [s for s in path if float(cost.extract(tuple(s["groups"]), s["depth"], dte.n_pkts).mean()) <= budget]
        if not cands:
            continue
        s = max(cands, key=lambda z: z["val_f1"])
        g = tuple(s["groups"])
        m = make("XGB", seed, light=True).fit(dtr.features(g, s["depth"]).to_numpy(np.float32), y[tr])
        p = m.predict(dte.features(g, s["depth"]).to_numpy(np.float32))
        rows.append({"protocol": prot, "seed": seed, "method": "Static, extraction-matched",
                     "state": f"{s['groups']}@{s['depth']}", "budget_us": budget, **metrics(y[te], p),
                     "extract_us": float(cost.extract(g, s["depth"], dte.n_pkts).mean()),
                     "delay_s": float(dte.t_detect[s["depth"]].mean())})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(res / "e6_static_matched.csv", index=False)


if __name__ == "__main__":
    main()
