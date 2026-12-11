"""Empirical acquisition cost of every feature group.

Runs the streaming extractor with a single group enabled over real packets
and reports the marginal time per packet (above the bare flow-table cost).
Group H is updated once per new flow, so its cost is reported per flow.

    python -m gcids.costs --pcap data/raw/iot23/<capture>/capture.pcap --out results/costs.json
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from .groups import ALL_GROUPS
from .stream import StreamExtractor, decode, iter_pcap


def measure(pcap: str | Path, limit: int = 200_000, repeats: int = 5) -> dict:
    pkts = []
    t0 = time.perf_counter()
    for ts, data in iter_pcap(pcap, limit):
        k = decode(data)
        if k is not None:
            pkts.append((ts, k))
    t_decode = (time.perf_counter() - t0) / max(len(pkts), 1)

    def run(groups):
        best = np.inf
        n_flows = 0
        for _ in range(repeats):
            ex = StreamExtractor(groups)
            t = time.perf_counter()
            for ts, k in pkts:
                ex.packet(ts, k)
            for st in ex.flows.values():
                ex.features(st)
            best = min(best, time.perf_counter() - t)
            n_flows = len(ex.flows)
        return best, n_flows

    base, n_flows = run([])
    res = {"packets": len(pkts), "flows": n_flows, "decode_us_per_pkt": t_decode * 1e6,
           "flowtable_us_per_pkt": base / len(pkts) * 1e6, "groups": {}}
    for g in ALL_GROUPS:
        t, _ = run([g])
        marg = max(t - base, 0.0)
        res["groups"][g] = {"us_per_pkt": marg / len(pkts) * 1e6, "us_per_flow": marg / n_flows * 1e6}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pcap", nargs="+", required=True)
    ap.add_argument("--out", default="results/costs.json")
    ap.add_argument("--limit", type=int, default=200_000)
    a = ap.parse_args()
    runs = [measure(p, a.limit) for p in a.pcap]
    # pool by packet-weighted average
    tot = sum(r["packets"] for r in runs)
    agg = {"pcaps": [str(p) for p in a.pcap], "packets": tot,
           "decode_us_per_pkt": sum(r["decode_us_per_pkt"] * r["packets"] for r in runs) / tot,
           "flowtable_us_per_pkt": sum(r["flowtable_us_per_pkt"] * r["packets"] for r in runs) / tot,
           "groups": {}}
    for g in ALL_GROUPS:
        agg["groups"][g] = {
            "us_per_pkt": sum(r["groups"][g]["us_per_pkt"] * r["packets"] for r in runs) / tot,
            "us_per_flow": sum(r["groups"][g]["us_per_flow"] * r["flows"] for r in runs) / sum(r["flows"] for r in runs),
        }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(agg, indent=2))
    print(json.dumps(agg, indent=2))


if __name__ == "__main__":
    main()
