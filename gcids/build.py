"""PCAP + Zeek labels -> per-capture feature tables at several packet depths.

    python -m gcids.build --raw data/raw/iot23 --out data/processed/iot23
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .features import assign_packets, host_context, session_features, sessionize
from .labels import read_conn_labeled
from .pcap import parse_pcap

DEPTHS = [1, 2, 3, 5, 8, None]  # None = whole session (base-paper setting)

FAMILY = {
    "CTU-Honeypot-Capture-4-1": "Benign-PhilipsHue",
    "CTU-Honeypot-Capture-5-1": "Benign-AmazonEcho",
    "CTU-Honeypot-Capture-7-1_Somfy-01": "Benign-SomfyLock",
    "CTU-IoT-Malware-Capture-1-1": "HideAndSeek",
    "CTU-IoT-Malware-Capture-3-1": "Muhstik",
    "CTU-IoT-Malware-Capture-8-1": "Hakai",
    "CTU-IoT-Malware-Capture-20-1": "Torii",
    "CTU-IoT-Malware-Capture-21-1": "Torii",
    "CTU-IoT-Malware-Capture-34-1": "Mirai",
    "CTU-IoT-Malware-Capture-42-1": "Trojan",
    "CTU-IoT-Malware-Capture-48-1": "Mirai",
    "CTU-IoT-Malware-Capture-49-1": "Mirai",
    "CTU-IoT-Malware-Capture-36-1": "Okiru",
    "CTU-IoT-Malware-Capture-9-1": "Hajime",
}


def dname(n):
    return "all" if n is None else str(n)


def build_capture(cap_dir: Path, out_root: Path) -> dict:
    cap = cap_dir.name
    out = out_root / cap
    if (out / "stats.json").exists():
        return json.loads((out / "stats.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    pcaps = sorted(p for p in cap_dir.glob("*.pcap"))
    if not pcaps:
        raise FileNotFoundError(f"no pcap in {cap_dir}")
    pk, pst = parse_pcap(pcaps[0])
    conns = read_conn_labeled(cap_dir / "conn.log.labeled")
    t_parse = time.perf_counter() - t0
    sid, fwd = assign_packets(pk, conns)
    matched = float((sid >= 0).mean()) if len(sid) else 0.0
    t1 = time.perf_counter()
    feats = {}
    for n in DEPTHS:
        feats[n] = session_features(pk, sid, fwd, n)
    t_feat = time.perf_counter() - t1
    hc = host_context(conns)
    sids = feats[None]["sid"].to_numpy()
    meta = conns.iloc[sids][["ts", "uid", "orig_h", "resp_h", "id.orig_p", "id.resp_p", "proto_num",
                             "cls", "is_malicious", "detailed-label", "conn_state"]].reset_index(drop=True)
    meta.insert(0, "sid", sids)
    meta["capture"] = cap
    meta["family"] = FAMILY.get(cap, "unknown")
    meta["n_pkts"] = feats[None]["n_used"].to_numpy()
    meta.to_parquet(out / "meta.parquet", index=False)
    hc.iloc[sids].reset_index(drop=True).to_parquet(out / "host.parquet", index=False)
    for n, f in feats.items():
        f = f.set_index("sid").reindex(sids).reset_index()
        f.to_parquet(out / f"features_n{dname(n)}.parquet", index=False)
    stats = dict(capture=cap, family=FAMILY.get(cap, "unknown"), pcap=pcaps[0].name,
                 pcap_mb=round(pst.bytes / 1e6, 2), packets=pst.packets, ipv4_packets=pst.ipv4,
                 matched_packet_frac=round(matched, 4), zeek_conns=len(conns), sessions=len(meta),
                 parse_s=round(t_parse, 2), parse_pkts_per_s=round(pst.packets / max(pst.seconds, 1e-9)),
                 feature_s=round(t_feat, 2), total_s=round(time.perf_counter() - t0, 2),
                 classes=meta["cls"].value_counts().to_dict(),
                 conn_classes=conns["cls"].value_counts().to_dict())
    (out / "stats.json").write_text(json.dumps(stats, indent=2))
    return stats


def medbiot_label(stem: str):
    """MedBIoT labels are per capture file: <bot>_<leg|mal>[_CC|_spread]_<device>."""
    parts = stem.split("_")
    bot, kind = parts[0], parts[1]
    device = parts[-1]
    if kind == "leg":
        return "Benign", "Benign", device
    phase = "C&C" if "CC" in parts else ("Spread" if "spread" in parts else "")
    name = {"bashlite": "BashLite", "mirai": "Mirai", "torii": "Torii"}[bot]
    return (f"{name}-{phase}" if phase else name), name, device


def build_medbiot_file(pcap: Path, out_root: Path, max_packets: int = 3_000_000) -> dict:
    cap = pcap.stem
    out = out_root / cap
    if (out / "stats.json").exists():
        return json.loads((out / "stats.json").read_text())
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    pk, pst = parse_pcap(pcap)
    if len(pk) > max_packets:  # very long benign captures: keep the first max_packets (time-contiguous)
        pk = pk.iloc[:max_packets].reset_index(drop=True)
    sid, fwd, conns = sessionize(pk)
    cls, fam, device = medbiot_label(cap)
    feats = {n: session_features(pk, sid, fwd, n) for n in DEPTHS}
    hc = host_context(conns)
    sids = feats[None]["sid"].to_numpy()
    meta = conns.iloc[sids][["ts", "uid", "orig_h", "resp_h", "id.orig_p", "id.resp_p", "proto_num"]].reset_index(drop=True)
    meta.insert(0, "sid", sids)
    meta["cls"] = cls
    meta["is_malicious"] = int(cls != "Benign")
    meta["detailed-label"] = cls
    meta["conn_state"] = "-"
    meta["capture"] = cap
    meta["family"] = fam
    meta["device"] = device
    meta["n_pkts"] = feats[None]["n_used"].to_numpy()
    meta.to_parquet(out / "meta.parquet", index=False)
    hc.iloc[sids].reset_index(drop=True).to_parquet(out / "host.parquet", index=False)
    for n, f in feats.items():
        f.set_index("sid").reindex(sids).reset_index().to_parquet(out / f"features_n{dname(n)}.parquet", index=False)
    stats = dict(capture=cap, family=fam, device=device, pcap=pcap.name, pcap_mb=round(pst.bytes / 1e6, 2),
                 packets=pst.packets, ipv4_packets=pst.ipv4, used_packets=len(pk), matched_packet_frac=1.0,
                 sessions=len(meta), parse_s=round(pst.seconds, 2),
                 parse_pkts_per_s=round(pst.packets / max(pst.seconds, 1e-9)),
                 total_s=round(time.perf_counter() - t0, 2), classes={cls: len(meta)}, extra=pst.extra)
    (out / "stats.json").write_text(json.dumps(stats, indent=2))
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["iot23", "medbiot"], default="iot23")
    ap.add_argument("--raw")
    ap.add_argument("--out")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    raw = Path(a.raw or f"data/raw/{a.dataset}")
    out = Path(a.out or f"data/processed/{a.dataset}")
    if a.dataset == "medbiot":
        jobs = sorted(raw.rglob("*.pcap"))
        fn = build_medbiot_file
    else:
        jobs = [d for d in sorted(raw.iterdir())
                if d.is_dir() and (d / "conn.log.labeled").exists() and list(d.glob("*.pcap"))]
        fn = build_capture
    if a.only:
        jobs = [d for d in jobs if d.name in a.only or d.stem in a.only]
    with cf.ProcessPoolExecutor(a.workers) as ex:
        futs = {ex.submit(fn, d, out): d.name for d in jobs}
        for f in cf.as_completed(futs):
            try:
                s = f.result()
                print(json.dumps({k: s[k] for k in ("capture", "packets", "sessions", "matched_packet_frac",
                                                     "parse_pkts_per_s", "total_s")}), flush=True)
                print("   classes:", s["classes"], flush=True)
            except Exception as e:
                print(f"FAILED {futs[f]}: {e!r}", flush=True)
                raise


if __name__ == "__main__":
    main()
