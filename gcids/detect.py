"""Train a deployable GroupCascade and run it online over a PCAP (packet-by-packet).

    python -m gcids.detect train  --dataset iot23 --out models/groupcascade_iot23.pkl
    python -m gcids.detect run    --model models/groupcascade_iot23.pkl --pcap some.pcap [--limit 200000]

The online detector keeps per-flow state only for the groups the cascade
uses. A stage at depth n fires when a flow reaches n packets (depth "all"
fires when the flow goes idle or the capture ends); a flow is decided at the
first stage whose confidence >= tau. Each decision is printed with the stage,
the number of packets observed and the time elapsed since the flow started.
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
from collections import Counter
from pathlib import Path

import numpy as np

from .cascade import DEPTH_N, CostModel, GroupCascade
from .data import load
from .groups import features_of
from .stream import StreamExtractor, decode, iter_pcap


def fmt_flow(fk):
    (ip_a, p_a), (ip_b, p_b), proto = fk
    ip = lambda v: ".".join(str((v >> s) & 255) for s in (24, 16, 8, 0))
    return f"{ip(ip_a)}:{p_a} <-> {ip(ip_b)}:{p_b} {dict([(6, 'tcp'), (17, 'udp'), (1, 'icmp')]).get(proto, proto)}"


def train(dataset: str, out: str, cap: int = 20000):
    ds = load(f"data/processed/{dataset}", cap_per_class=cap)
    y = ds.meta["cls"].to_numpy()
    cost = CostModel.from_json(json.loads(Path("results/costs.json").read_text()))
    gc = GroupCascade(cost, seed=0).fit(ds, y)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        pickle.dump(gc, f)
    print(json.dumps({"stages": gc.describe(), "tau": gc.tau, "size_kb": gc.size_kb()}, indent=2))


def run(model_path: str, pcap: str, limit: int | None = None, idle: float = 60.0, quiet: bool = False):
    with open(model_path, "rb") as f:
        gc: GroupCascade = pickle.load(f)
    groups_needed = sorted({g for s in gc.stages for g in s.groups})
    ex = StreamExtractor(groups_needed, depth=max(DEPTH_N[s.depth] for s in gc.stages), flow_timeout=idle)
    classes = gc.stages[0].model.classes_
    decided: dict = {}
    stats = Counter()
    exits = Counter()
    lat_pkts, lat_time = [], []
    cost_total = 0.0

    def try_stages(fk, st, final=False):
        nonlocal cost_total
        n = st["_n"]
        for i, s in enumerate(gc.stages):
            need = DEPTH_N[s.depth]
            if st.get("_next", 0) > i:
                continue
            if n < need and not final:
                return
            if need >= 10**9 and not final:
                return
            ex.features(st)
            x = np.array([[float(st.get(c, 0.0)) for c in features_of(s.groups)]], np.float32)
            p = s.model.predict_proba(x)[0]
            st["_next"] = i + 1
            last = i == len(gc.stages) - 1
            label = classes[int(p.argmax())]
            tb, tm = (gc.tau, gc.tau) if np.isscalar(gc.tau) else gc.tau
            if p.max() >= (tb if label == gc.benign_label else tm) or last or final:
                decided[fk] = label
                stats[label] += 1
                exits[i + 1] += 1
                lat_pkts.append(n)
                lat_time.append(st["_last"] - st["_ts0"])
                cost_total += float(gc.cost.extract(s.groups, s.depth, np.array([n]))[0])
                if label != "Benign" and not quiet:
                    print(f"ALERT {label:9s} stage={i + 1} pkts={n:<3d} t+{st['_last'] - st['_ts0']:.3f}s "
                          f"conf={p.max():.3f} {fmt_flow(fk)}")
                return

    t0 = time.perf_counter()
    n_pk = 0
    for ts, data in iter_pcap(pcap, limit):
        k = decode(data)
        if k is None:
            continue
        n_pk += 1
        fk, st, n = ex.packet(ts, k)
        if st["_n"] == 1 and fk in decided:  # flow table entry was recycled after idle timeout
            del decided[fk]
        if fk not in decided:
            try_stages(fk, st)
    for fk, st in ex.flows.items():  # capture end: flush undecided flows
        if fk not in decided:
            try_stages(fk, st, final=True)
    dt = time.perf_counter() - t0
    summary = {"packets": n_pk, "flow_decisions": sum(stats.values()), "wall_s": round(dt, 2),
               "pkts_per_s": round(n_pk / dt), "decisions": dict(stats),
               "exit_stage": dict(sorted(exits.items())),
               "median_pkts_to_decision": float(np.median(lat_pkts)) if lat_pkts else 0,
               "median_s_to_decision": float(np.median(lat_time)) if lat_time else 0,
               "mean_model_cost_us_per_flow": cost_total / max(len(decided), 1)}
    print(json.dumps(summary, indent=2))
    return summary


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--dataset", default="iot23")
    t.add_argument("--out", default="models/groupcascade_iot23.pkl")
    r = sub.add_parser("run")
    r.add_argument("--model", default="models/groupcascade_iot23.pkl")
    r.add_argument("--pcap", required=True)
    r.add_argument("--limit", type=int)
    r.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    if a.cmd == "train":
        train(a.dataset, a.out)
    else:
        run(a.model, a.pcap, a.limit, quiet=a.quiet)


if __name__ == "__main__":
    main()
