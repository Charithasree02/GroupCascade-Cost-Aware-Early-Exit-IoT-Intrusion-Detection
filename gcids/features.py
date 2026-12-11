"""Session construction and grouped semantic feature extraction.

* ``assign_packets`` maps every parsed packet to its ground-truth Zeek
  connection (session) by direction-free 5-tuple + time, so labels are exact.
* ``session_features`` computes all packet-level groups (B F S C P T Z) for
  each session using only its first ``n`` packets (``n=None`` = whole
  session, the base-paper setting). Segment reductions (``np.*.reduceat``)
  keep this fully vectorised.
* ``host_context`` computes the causal cross-flow group H.
* ``merge_sessions`` is the base paper's 5-tuple session merging with
  gap ``t`` and first-``k`` truncation (Sec. III-C).
"""
from __future__ import annotations

from collections import Counter, deque

import numpy as np
import pandas as pd

from .labels import endpoint_key
from .pcap import APP_DNS, APP_NONE

SYN, ACK, FIN, RST, PSH, URG = 0x02, 0x10, 0x01, 0x04, 0x08, 0x20
STATE_CODES = ["S0", "REJ", "S1", "SF", "RSTO", "RSTR", "SH", "OTH",
               "UDP_1WAY", "UDP_2WAY", "ICMP_1WAY", "ICMP_2WAY"]


def assign_packets(pk: pd.DataFrame, conns: pd.DataFrame, slack: float = 5.0):
    """Return (sid, is_fwd) per packet; sid=-1 when no Zeek connection matches."""
    icmp_p = pk["proto"].to_numpy() == 1
    sp = np.where(icmp_p, 0, pk["sport"].to_numpy())
    dp = np.where(icmp_p, 0, pk["dport"].to_numpy())
    pkey = endpoint_key(pk["src"].to_numpy(), sp, pk["dst"].to_numpy(), dp, pk["proto"].to_numpy())
    icmp_c = conns["proto_num"].to_numpy() == 1
    cop = np.where(icmp_c, 0, conns["id.orig_p"].to_numpy())
    crp = np.where(icmp_c, 0, conns["id.resp_p"].to_numpy())
    ckey = endpoint_key(conns["orig_h"].to_numpy(), cop, conns["resp_h"].to_numpy(), crp,
                        conns["proto_num"].to_numpy())
    left = pd.DataFrame({"ts": pk["ts"].to_numpy() + 1e-5, "key": pkey, "pidx": np.arange(len(pk))})
    right = pd.DataFrame({"ts": conns["ts"].to_numpy(), "key": ckey, "cidx": np.arange(len(conns))})
    left = left.sort_values("ts", kind="stable")
    right = right.sort_values("ts", kind="stable")
    m = pd.merge_asof(left, right, on="ts", by="key", direction="backward")
    m = m.sort_values("pidx")
    cidx = m["cidx"].to_numpy()
    ok = ~np.isnan(cidx)
    sid = np.full(len(pk), -1, np.int64)
    ci = cidx[ok].astype(np.int64)
    end = conns["ts"].to_numpy()[ci] + conns["duration"].to_numpy()[ci] + slack
    good = pk["ts"].to_numpy()[ok] <= end
    sid_ok = np.where(good, ci, -1)
    sid[ok] = sid_ok
    # direction relative to Zeek originator
    s = np.clip(sid, 0, None)
    fwd = (pk["src"].to_numpy() == conns["orig_h"].to_numpy()[s]) & \
          (icmp_p | (pk["sport"].to_numpy() == conns["id.orig_p"].to_numpy()[s]))
    return sid, fwd


def sessionize(pk: pd.DataFrame, timeout: float = 60.0):
    """Label-free sessioniser (used when no Zeek log exists, e.g. MedBIoT).

    Packets sharing the direction-free 5-tuple belong to one session until an
    idle gap > ``timeout`` s or, for TCP, a fresh SYN after the session closed.
    The originator is the first packet's sender, except that a first-seen
    SYN-ACK flips it (Zeek's rule). Returns (sid, fwd, conns-like meta).
    """
    icmp = pk["proto"].to_numpy() == 1
    sp = np.where(icmp, 0, pk["sport"].to_numpy())
    dp = np.where(icmp, 0, pk["dport"].to_numpy())
    key = endpoint_key(pk["src"].to_numpy(), sp, pk["dst"].to_numpy(), dp, pk["proto"].to_numpy())
    ts = pk["ts"].to_numpy()
    order = np.lexsort((ts, key))
    k, t = key[order], ts[order]
    fl = pk["flags"].to_numpy()[order].astype(np.int64)
    newkey = np.r_[True, k[1:] != k[:-1]]
    gap = np.r_[np.inf, np.diff(t)]
    # TCP: a pure SYN after a FIN/RST seen earlier in the same key starts a new session
    closed = ((fl & (FIN | RST)) > 0).astype(np.int64)
    seg_for_close = np.cumsum(newkey)
    closed_before = pd.Series(closed).groupby(seg_for_close).cumsum().shift(fill_value=0).to_numpy() > 0
    closed_before &= ~newkey
    pure_syn = ((fl & SYN) > 0) & ((fl & ACK) == 0)
    new = newkey | (gap > timeout) | (pure_syn & closed_before)
    sid_sorted = np.cumsum(new) - 1
    sid = np.empty(len(pk), np.int64)
    sid[order] = sid_sorted
    first = order[new]
    src, dst = pk["src"].to_numpy(), pk["dst"].to_numpy()
    spt, dpt = pk["sport"].to_numpy(), pk["dport"].to_numpy()
    f0 = pk["flags"].to_numpy()[first].astype(np.int64)
    flip = (pk["proto"].to_numpy()[first] == 6) & ((f0 & SYN) > 0) & ((f0 & ACK) > 0)
    oh = np.where(flip, dst[first], src[first])
    rh = np.where(flip, src[first], dst[first])
    op = np.where(flip, dpt[first], spt[first])
    rp = np.where(flip, spt[first], dpt[first])
    last_ts = pd.Series(t).groupby(sid_sorted).max().to_numpy()
    meta = pd.DataFrame({"ts": ts[first], "uid": np.arange(len(first)).astype(str), "orig_h": oh, "resp_h": rh,
                         "id.orig_p": op.astype(np.int64), "id.resp_p": rp.astype(np.int64),
                         "proto_num": pk["proto"].to_numpy()[first].astype(np.int64),
                         "duration": last_ts - ts[first]})
    s = sid
    is_icmp = icmp
    fwd = (src == meta["orig_h"].to_numpy()[s]) & (is_icmp | (spt == meta["id.orig_p"].to_numpy()[s]))
    return sid, fwd, meta


def _segments(sid_sorted):
    starts = np.flatnonzero(np.r_[True, sid_sorted[1:] != sid_sorted[:-1]])
    return starts


def session_features(pk: pd.DataFrame, sid: np.ndarray, fwd: np.ndarray, n: int | None = None) -> pd.DataFrame:
    """Packet-level group features (B F S C P T Z) per session from its first n packets."""
    m = sid >= 0
    order = np.lexsort((pk["ts"].to_numpy()[m], sid[m]))
    idx = np.flatnonzero(m)[order]
    s_sid = sid[idx]
    starts = _segments(s_sid)
    if n is not None:
        rank = np.arange(len(s_sid)) - np.repeat(starts, np.diff(np.r_[starts, len(s_sid)]))
        keep = rank < n
        idx, s_sid = idx[keep], s_sid[keep]
        starts = _segments(s_sid)
    seglen = np.diff(np.r_[starts, len(s_sid)])
    owner = np.repeat(np.arange(len(starts)), seglen)
    N = len(idx)
    pos = np.arange(N)

    def col(c, dt=np.float64):
        return pk[c].to_numpy()[idx].astype(dt)

    ts = col("ts")
    d_f = fwd[idx]
    d_b = ~d_f
    fl = col("flags", np.int64)
    ln = col("ip_len")
    pl = col("plen")
    proto = col("proto", np.int64)
    ttl = col("ttl")
    win = col("win")
    thl = col("thl")
    app = col("app", np.int64)
    sport = col("sport", np.int64)
    dport = col("dport", np.int64)

    def ssum(x):
        return np.add.reduceat(x, starts) if N else np.zeros(0)

    def smax(x):
        return np.maximum.reduceat(x, starts)

    def smin(x):
        return np.minimum.reduceat(x, starts)

    def first_where(mask):
        """index (into sorted arrays) of first packet satisfying mask per session, -1 if none."""
        BIG = N + 1
        fi = np.minimum.reduceat(np.where(mask, pos, BIG), starts)
        return np.where(fi >= BIG, -1, fi)

    out: dict[str, np.ndarray] = {}
    # --- B: basic information (first packet = originator's first packet)
    first = starts
    out["proto"] = proto[first]
    is_fwd0 = d_f[first]
    out["orig_port"] = np.where(is_fwd0, sport[first], dport[first])
    out["resp_port"] = np.where(is_fwd0, dport[first], sport[first])
    rp = out["resp_port"]
    out["resp_port_class"] = np.where(proto[first] == 1, 3, np.where(rp < 1024, 0, np.where(rp < 49152, 1, 2)))
    out["ttl_first"] = ttl[first]
    fp = first_where(pl > 0)
    has_p = fp >= 0
    fpi = np.clip(fp, 0, None)
    app_first = np.where(has_p, app[fpi], APP_NONE)
    dns_port = (proto[first] == 17) & ((rp == 53) | (rp == 5353))
    out["app_first"] = np.where(dns_port & has_p, APP_DNS, app_first)

    # --- F: TCP flags, per direction
    syn = (fl & SYN) > 0
    ack = (fl & ACK) > 0
    finb = (fl & FIN) > 0
    rst = (fl & RST) > 0
    flag_defs = {
        "syn": syn & ~ack, "synack": syn & ack, "ack": ack, "psh": (fl & PSH) > 0,
        "fin": finb, "finack": finb & ack, "rst": rst & ~ack, "rstack": rst & ack, "urg": (fl & URG) > 0,
    }
    for d, dm in (("fwd", d_f), ("bwd", d_b)):
        for k, fm in flag_defs.items():
            out[f"{d}_{k}"] = ssum((fm & dm).astype(np.float64))

    # --- C: communication (F29-F33)
    t0 = ts[first]
    t_last = smax(ts)
    out["duration"] = t_last - t0
    out["fwd_pkts"] = ssum(d_f.astype(np.float64))
    out["bwd_pkts"] = ssum(d_b.astype(np.float64))
    out["fwd_bytes"] = ssum(ln * d_f)
    out["bwd_bytes"] = ssum(ln * d_b)
    out["pkt_ratio"] = out["bwd_pkts"] / np.maximum(out["fwd_pkts"], 1)
    out["byte_ratio"] = out["bwd_bytes"] / np.maximum(out["fwd_bytes"], 1)

    # --- S: transmission status (Zeek-like connection state from flags seen so far)
    fsyn, bsynack = out["fwd_syn"] > 0, out["bwd_synack"] > 0
    brst = (out["bwd_rst"] + out["bwd_rstack"]) > 0
    frst = (out["fwd_rst"] + out["fwd_rstack"]) > 0
    est = bsynack & (out["fwd_ack"] > 0)
    resp = out["bwd_pkts"] > 0
    ffin, bfin = out["fwd_fin"] > 0, out["bwd_fin"] > 0
    tcp = out["proto"] == 6
    st = np.full(len(starts), 7)  # OTH
    st = np.where(tcp & fsyn & ~resp, 0, st)
    st = np.where(tcp & fsyn & brst & ~bsynack, 1, st)
    st = np.where(tcp & est, 2, st)
    st = np.where(tcp & est & ffin & bfin, 3, st)
    st = np.where(tcp & est & frst, 4, st)
    st = np.where(tcp & est & brst & ~frst, 5, st)
    st = np.where(tcp & fsyn & ffin & ~bsynack, 6, st)
    st = np.where(out["proto"] == 17, np.where(resp, 9, 8), st)
    st = np.where(out["proto"] == 1, np.where(resp, 11, 10), st)
    out["state"] = st
    out["handshake_ok"] = est.astype(np.float64)
    out["resp_seen"] = resp.astype(np.float64)
    out["closed_fin"] = (ffin | bfin).astype(np.float64)
    out["closed_rst"] = (frst | brst).astype(np.float64)

    # --- P: payload
    out["fwd_payload"] = ssum(pl * d_f)
    out["bwd_payload"] = ssum(pl * d_b)
    out["payload_pkts"] = ssum((pl > 0).astype(np.float64))
    out["first_payload_len"] = np.where(has_p, pl[fpi], 0)
    out["first_payload_ent"] = np.where(has_p, col("p_ent")[fpi], 0)
    out["first_payload_print"] = np.where(has_p, col("p_print")[fpi], 0)
    out["first_payload_dir"] = np.where(has_p, np.where(d_f[fpi], 1, 2), 0)

    # --- T: timing
    dt = np.diff(ts, prepend=ts[0] if N else 0)
    dt[starts] = 0.0
    cnt = seglen.astype(np.float64)
    nint = np.maximum(cnt - 1, 1)
    out["iat_mean"] = ssum(dt) / nint
    out["iat_std"] = np.sqrt(np.maximum(ssum(dt * dt) / nint - out["iat_mean"] ** 2, 0)) * (cnt > 1)
    dmin = dt.copy()
    dmin[starts] = np.inf
    mn = smin(dmin)
    out["iat_min"] = np.where(np.isfinite(mn), mn, 0)
    out["iat_max"] = smax(dt)
    ff = first_where(d_f)
    lf = np.maximum.reduceat(np.where(d_f, pos, -1), starts)
    nf = out["fwd_pkts"]
    out["fwd_iat_mean"] = np.where(nf > 1, (ts[np.clip(lf, 0, None)] - ts[np.clip(ff, 0, None)]) / np.maximum(nf - 1, 1), 0)
    fb = first_where(d_b)
    out["first_resp_lat"] = np.where(fb >= 0, ts[np.clip(fb, 0, None)] - t0, -1.0)
    sw = np.r_[False, d_f[1:] != d_f[:-1]] if N else np.zeros(0, bool)
    sw[starts] = False
    out["dir_switches"] = ssum(sw.astype(np.float64))

    # --- Z: size / header shape
    for d, dm, nn in (("fwd", d_f, out["fwd_pkts"]), ("bwd", d_b, out["bwd_pkts"])):
        s1 = ssum(ln * dm)
        s2 = ssum(ln * ln * dm)
        mean = s1 / np.maximum(nn, 1)
        out[f"{d}_len_mean"] = mean
        out[f"{d}_len_std"] = np.sqrt(np.maximum(s2 / np.maximum(nn, 1) - mean ** 2, 0))
        out[f"{d}_len_max"] = smax(np.where(dm, ln, 0))
    mnl = smin(np.where(d_f, ln, np.inf))
    out["fwd_len_min"] = np.where(np.isfinite(mnl), mnl, 0)
    out["win_fwd_first"] = np.where(ff >= 0, win[np.clip(ff, 0, None)], 0)
    out["win_bwd_first"] = np.where(fb >= 0, win[np.clip(fb, 0, None)], 0)
    out["thl_fwd_first"] = np.where(ff >= 0, thl[np.clip(ff, 0, None)], 0)
    out["ttl_bwd_first"] = np.where(fb >= 0, ttl[np.clip(fb, 0, None)], 0)

    df = pd.DataFrame({k: np.asarray(v, np.float32) for k, v in out.items()})
    df.insert(0, "sid", s_sid[starts])
    df["n_used"] = seglen
    df["t_detect"] = (t_last - t0).astype(np.float32)  # time needed to observe these packets
    return df


def host_context(meta: pd.DataFrame, window: float = 60.0) -> pd.DataFrame:
    """Causal cross-flow context of the originating host over the previous ``window`` s.

    Only sessions that *started before* the current one are used, so the
    feature is computable at the current session's first packet.
    """
    order = np.argsort(meta["ts"].to_numpy(), kind="stable")
    ts = meta["ts"].to_numpy()[order]
    oh = meta["orig_h"].to_numpy()[order]
    rh = meta["resp_h"].to_numpy()[order]
    rp = meta["id.resp_p"].to_numpy()[order]
    pr = meta["proto_num"].to_numpy()[order]
    n = len(ts)
    res = np.zeros((n, 10), np.float32)
    state: dict = {}
    for i in range(n):
        h = oh[i]
        s = state.get(h)
        if s is None:
            s = state[h] = {"q": deque(), "dst": Counter(), "port": Counter(), "proto": Counter(), "last": None}
        q = s["q"]
        t = ts[i]
        while q and q[0][0] < t - window:
            _, d, p, r = q.popleft()
            for c, k in ((s["dst"], d), (s["port"], p), (s["proto"], r)):
                c[k] -= 1
                if c[k] == 0:
                    del c[k]
        m = len(q)
        if m:
            pt = s["proto"]
            fr = np.array([pt.get(6, 0), pt.get(17, 0), pt.get(1, 0)], np.float64) / m
            pv = np.array(list(pt.values()), np.float64) / m
            ent = float(-(pv * np.log2(pv)).sum())
            res[i] = (m, len(s["dst"]), len(s["port"]), fr[0], fr[1], fr[2], ent,
                      s["port"].get(rp[i], 0) / m, s["dst"].get(rh[i], 0) / m, t - s["last"])
        else:
            res[i, 9] = window  # no previous activity in window
        q.append((t, rh[i], rp[i], pr[i]))
        s["dst"][rh[i]] += 1
        s["port"][rp[i]] += 1
        s["proto"][pr[i]] += 1
        s["last"] = t
    cols = ["h_conns", "h_uniq_dst", "h_uniq_dport", "h_tcp_frac", "h_udp_frac", "h_icmp_frac",
            "h_proto_ent", "h_same_dport_frac", "h_same_dst_frac", "h_gap"]
    out = pd.DataFrame(res, columns=cols)
    out["h_gap"] = np.minimum(out["h_gap"], window)
    inv = np.empty(n, np.int64)
    inv[order] = np.arange(n)
    return out.iloc[inv].reset_index(drop=True)


def merge_sessions(meta: pd.DataFrame, t_gap: float = 60.0, k: int = 1) -> np.ndarray:
    """Base-paper session merging: same directional 5-tuple and gap <= t -> one flow; keep first k."""
    key = ["orig_h", "id.orig_p", "resp_h", "id.resp_p", "proto_num"]
    df = meta[key + ["ts"]].copy()
    df["_i"] = np.arange(len(df))
    df = df.sort_values(key + ["ts"], kind="stable")
    same = (df[key].shift() == df[key]).all(axis=1).to_numpy()
    gap = df["ts"].diff().to_numpy()
    new_flow = ~same | (gap > t_gap)
    flow_id = np.cumsum(new_flow)
    rank = df.groupby(flow_id).cumcount().to_numpy()
    keep = np.zeros(len(df), bool)
    keep[df["_i"].to_numpy()[rank < k]] = True
    return keep
