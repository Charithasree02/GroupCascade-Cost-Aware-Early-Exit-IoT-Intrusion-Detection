"""Ground truth: IoT-23 Zeek ``conn.log.labeled`` reader and label normalisation."""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np
import pandas as pd

from .pcap import ip_to_int

# IoT-23 detailed labels -> behaviour classes used for multi-class detection.
# (The base paper likewise merges DoS and DDoS into one class.)
CLASS_MAP = {
    "-": "Benign",
    "benign": "Benign",
    "partofahorizontalportscan": "PortScan",
    "partofahorizontalportscan-attack": "PortScan",
    "c&c": "C&C",
    "c&c-heartbeat": "C&C",
    "c&c-filedownload": "C&C",
    "c&c-torii": "C&C",
    "c&c-mirai": "C&C",
    "c&c-heartbeat-attack": "C&C",
    "c&c-heartbeat-filedownload": "C&C",
    "c&c-partofahorizontalportscan": "C&C",
    "ddos": "DDoS",
    "attack": "Attack",
    "filedownload": "FileDownload",
    "okiru": "Okiru",
    "okiru-attack": "Okiru",
}


def read_conn_labeled(path: str | Path) -> pd.DataFrame:
    """Read a Zeek conn.log.labeled file.

    IoT-23 quirk: the last three columns (tunnel_parents, label, detailed-label)
    are separated by spaces rather than tabs, so they are re-split here.
    """
    path = Path(path)
    fields = None
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("#fields"):
                fields = line.rstrip("\n").split("\t")[1:]
                break
    if fields is None:
        raise ValueError(f"{path}: no #fields header")
    # flatten the space-joined trailing header cell
    flat = []
    for c in fields:
        flat.extend(c.split())
    df = pd.read_csv(path, sep="\t", comment="#", header=None, dtype=str,
                     na_filter=False, engine="c", quoting=3)
    if df.shape[1] == len(flat):
        df.columns = flat
    else:
        # trailing space-separated triple lives in the last tab column
        base = flat[: df.shape[1] - 1]
        tail = df.iloc[:, -1].str.split(r"\s+", n=2, expand=True)
        df = df.iloc[:, :-1]
        df.columns = base
        for i, name in enumerate(flat[len(base):]):
            df[name] = tail[i] if i in tail.columns else "-"
    df = df.rename(columns={"det_label": "detailed-label"})  # naming differs between captures
    keep = ["ts", "uid", "id.orig_h", "id.orig_p", "id.resp_h", "id.resp_p", "proto",
            "service", "duration", "conn_state", "history", "orig_pkts", "resp_pkts",
            "label", "detailed-label"]
    df = df[[c for c in keep if c in df.columns]].copy()
    df["ts"] = df["ts"].astype(float)
    df["duration"] = pd.to_numeric(df["duration"].replace("-", "0"), errors="coerce").fillna(0.0)
    for c in ("id.orig_p", "id.resp_p", "orig_pkts", "resp_pkts"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(np.int64)
    df["orig_h"], ok1 = ip_to_int(df["id.orig_h"])
    df["resp_h"], ok2 = ip_to_int(df["id.resp_h"])
    df = df[ok1 & ok2].reset_index(drop=True)  # drop IPv6 conns
    df["proto_num"] = df["proto"].map({"tcp": 6, "udp": 17, "icmp": 1}).fillna(0).astype(np.int64)
    dl = df["detailed-label"].str.strip().str.lower()
    lab = df["label"].str.strip().str.lower()
    cls = dl.map(CLASS_MAP)
    cls = np.where(lab == "benign", "Benign", cls)
    df["cls"] = pd.Series(cls, index=df.index).fillna("Other")
    df["is_malicious"] = (df["cls"] != "Benign").astype(np.int8)
    return df


def endpoint_key(ip_a, port_a, ip_b, port_b, proto):
    """Direction-free 64-bit flow key (hash of the canonical 5-tuple)."""
    a = (np.asarray(ip_a, np.uint64) << np.uint64(16)) | np.asarray(port_a, np.uint64)
    b = (np.asarray(ip_b, np.uint64) << np.uint64(16)) | np.asarray(port_b, np.uint64)
    lo = np.minimum(a, b)
    hi = np.maximum(a, b)
    with np.errstate(over="ignore"):
        k = (lo * np.uint64(0x9E3779B97F4A7C15)) ^ (hi * np.uint64(0xC2B2AE3D27D4EB4F)) \
            ^ (np.asarray(proto, np.uint64) * np.uint64(0x165667B19E3779F9))
    return k
