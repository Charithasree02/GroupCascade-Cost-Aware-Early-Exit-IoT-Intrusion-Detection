"""Streaming (per-packet, online) feature extractor.

Each feature group is an independent incremental state machine, so a
deployment only pays for the groups it activates. This module is used to
(1) measure the per-packet acquisition cost of every group (the cost model
of GroupCascade), (2) cross-check the vectorised extractor, and (3) run the
online detector demo (``gcids.detect``).

Packets arrive as raw libpcap records; header decoding is shared by all
groups and reported separately as the parsing cost.
"""
from __future__ import annotations

import math
import struct
from collections import Counter, deque

from .features import ACK, FIN, PSH, RST, SYN, URG
from .pcap import APP_DNS, APP_HTTP, APP_NONE, APP_OTHER, APP_SSH, APP_TELNET, APP_TLS, PAYLOAD_WIN

_rec = struct.Struct("<IIII")


def iter_pcap(path, limit=None):
    """Yield (ts, bytes) records from a little-endian microsecond libpcap file."""
    with open(path, "rb") as f:
        gh = f.read(24)
        if gh[:4] != b"\xd4\xc3\xb2\xa1":
            raise ValueError("stream reader expects little-endian usec pcap")
        n = 0
        while True:
            h = f.read(16)
            if len(h) < 16:
                return
            s, u, c, _ = _rec.unpack(h)
            data = f.read(c)
            if len(data) < c:
                return
            yield s + u * 1e-6, data
            n += 1
            if limit and n >= limit:
                return


def decode(data):
    """Ethernet/IPv4 header decode -> tuple or None (shared parsing cost)."""
    if len(data) < 34:
        return None
    et = (data[12] << 8) | data[13]
    o = 14
    if et == 0x8100:
        et = (data[16] << 8) | data[17]
        o = 18
    if et != 0x0800 or (data[o] >> 4) != 4:
        return None
    ihl = (data[o] & 15) * 4
    ip_len = (data[o + 2] << 8) | data[o + 3]
    frag = ((data[o + 6] << 8) | data[o + 7]) & 0x1FFF
    ttl = data[o + 8]
    proto = data[o + 9]
    src = int.from_bytes(data[o + 12:o + 16], "big")
    dst = int.from_bytes(data[o + 16:o + 20], "big")
    l4 = o + ihl
    sport = dport = flags = win = thl = 0
    hdr = 0
    if proto == 6 and frag == 0 and len(data) >= l4 + 20:
        sport = (data[l4] << 8) | data[l4 + 1]
        dport = (data[l4 + 2] << 8) | data[l4 + 3]
        thl = (data[l4 + 12] >> 4) * 4
        flags = data[l4 + 13]
        win = (data[l4 + 14] << 8) | data[l4 + 15]
        hdr = thl
    elif proto == 17 and frag == 0 and len(data) >= l4 + 8:
        sport = (data[l4] << 8) | data[l4 + 1]
        dport = (data[l4 + 2] << 8) | data[l4 + 3]
        hdr = 8
    elif proto == 1 and len(data) >= l4 + 2:
        sport, dport = data[l4], data[l4 + 1]
        hdr = 8
    plen = max(ip_len - ihl - hdr, 0)
    pstart = l4 + hdr
    return (src, dst, sport, dport, proto, ip_len, ttl, flags, win, thl, plen, data, pstart)


def app_signature(p: bytes, proto, sport, dport):
    if proto == 17 and (sport in (53, 5353) or dport in (53, 5353)):
        return APP_DNS
    if len(p) >= 4:
        h = p[:4]
        if h[:3] in (b"GET", b"POS", b"HEA") or h == b"HTTP":
            return APP_HTTP
        if p[0] == 0x16 and p[1] == 0x03:
            return APP_TLS
        if h == b"SSH-":
            return APP_SSH
        if p[0] == 0xFF and 0xFB <= p[1] <= 0xFE:
            return APP_TELNET
    elif len(p) >= 2 and p[0] == 0xFF and 0xFB <= p[1] <= 0xFE:
        return APP_TELNET
    elif len(p) >= 2 and p[0] == 0x16 and p[1] == 0x03:
        return APP_TLS
    return APP_OTHER


def entropy_printable(p: bytes):
    w = p[:PAYLOAD_WIN]
    L = len(w)
    if not L:
        return 0.0, 0.0
    c = Counter(w)
    e = -sum((v / L) * math.log2(v / L) for v in c.values())
    pr = sum(1 for b in w if 32 <= b < 127 or b in (9, 10, 13)) / L
    return e, pr


# ----------------------------------------------------------------------------- group state machines
# Each group: init(st), update(st, pkt, fwd, first), finalize(st) -> dict


class GB:
    keys = ("proto", "orig_port", "resp_port", "resp_port_class", "ttl_first", "app_first")

    @staticmethod
    def update(st, k, fwd, first):
        if first:
            src, dst, sp, dp, proto = k[0], k[1], k[2], k[3], k[4]
            op, rp = (sp, dp) if fwd else (dp, sp)
            st["proto"], st["orig_port"], st["resp_port"] = proto, op, rp
            st["resp_port_class"] = 3 if proto == 1 else (0 if rp < 1024 else (1 if rp < 49152 else 2))
            st["ttl_first"] = k[6]
            st["app_first"] = APP_NONE
            st["_b_app"] = False
        if not st["_b_app"] and k[10] > 0:
            data, ps = k[11], k[12]
            st["app_first"] = app_signature(data[ps:ps + 4], st["proto"], st["orig_port"], st["resp_port"])
            st["_b_app"] = True


_FLAG_FUNCS = (
    ("syn", lambda f: (f & SYN) and not (f & ACK)), ("synack", lambda f: (f & SYN) and (f & ACK)),
    ("ack", lambda f: f & ACK), ("psh", lambda f: f & PSH), ("fin", lambda f: f & FIN),
    ("finack", lambda f: (f & FIN) and (f & ACK)), ("rst", lambda f: (f & RST) and not (f & ACK)),
    ("rstack", lambda f: (f & RST) and (f & ACK)), ("urg", lambda f: f & URG),
)


class GF:
    keys = tuple(f"{d}_{n}" for d in ("fwd", "bwd") for n, _ in _FLAG_FUNCS)

    @staticmethod
    def update(st, k, fwd, first):
        if first:
            for key in GF.keys:
                st[key] = 0
        f = k[7]
        if f:
            d = "fwd_" if fwd else "bwd_"
            for n, fn in _FLAG_FUNCS:
                if fn(f):
                    st[d + n] += 1


class GS:
    keys = ("state", "handshake_ok", "resp_seen", "closed_fin", "closed_rst")

    @staticmethod
    def update(st, k, fwd, first):
        if first:
            st["_s"] = [0, 0, 0, 0, 0, 0, 0, 0]  # fsyn bsynack fack brst frst ffin bfin resp
            st["_sproto"] = k[4]
        s = st["_s"]
        f = k[7]
        if fwd:
            if (f & SYN) and not (f & ACK):
                s[0] = 1
            if f & ACK:
                s[2] = 1
            if f & RST:
                s[4] = 1
            if f & FIN:
                s[5] = 1
        else:
            s[7] = 1
            if (f & SYN) and (f & ACK):
                s[1] = 1
            if f & RST:
                s[3] = 1
            if f & FIN:
                s[6] = 1

    @staticmethod
    def finalize(st):
        fsyn, bsa, fack, brst, frst, ffin, bfin, resp = st["_s"]
        p = st["_sproto"]
        est = bsa and fack
        s = 7
        if p == 6:
            if fsyn and not resp:
                s = 0
            if fsyn and brst and not bsa:
                s = 1
            if est:
                s = 2
            if est and ffin and bfin:
                s = 3
            if est and frst:
                s = 4
            if est and brst and not frst:
                s = 5
            if fsyn and ffin and not bsa:
                s = 6
        elif p == 17:
            s = 9 if resp else 8
        elif p == 1:
            s = 11 if resp else 10
        st.update(state=s, handshake_ok=float(est), resp_seen=float(resp),
                  closed_fin=float(ffin or bfin), closed_rst=float(frst or brst))


class GC:
    keys = ("duration", "fwd_pkts", "bwd_pkts", "fwd_bytes", "bwd_bytes", "pkt_ratio", "byte_ratio")

    @staticmethod
    def update(st, k, fwd, first, ts=None):
        if first:
            st.update(_c_t0=ts, _c_t1=ts, fwd_pkts=0, bwd_pkts=0, fwd_bytes=0, bwd_bytes=0)
        st["_c_t1"] = ts
        if fwd:
            st["fwd_pkts"] += 1
            st["fwd_bytes"] += k[5]
        else:
            st["bwd_pkts"] += 1
            st["bwd_bytes"] += k[5]

    @staticmethod
    def finalize(st):
        st["duration"] = st["_c_t1"] - st["_c_t0"]
        st["pkt_ratio"] = st["bwd_pkts"] / max(st["fwd_pkts"], 1)
        st["byte_ratio"] = st["bwd_bytes"] / max(st["fwd_bytes"], 1)


class GP:
    keys = ("fwd_payload", "bwd_payload", "payload_pkts", "first_payload_len", "first_payload_ent",
            "first_payload_print", "first_payload_dir")

    @staticmethod
    def update(st, k, fwd, first):
        if first:
            st.update(fwd_payload=0, bwd_payload=0, payload_pkts=0, first_payload_len=0,
                      first_payload_ent=0.0, first_payload_print=0.0, first_payload_dir=0)
        pl = k[10]
        if pl:
            if fwd:
                st["fwd_payload"] += pl
            else:
                st["bwd_payload"] += pl
            st["payload_pkts"] += 1
            if not st["first_payload_dir"]:
                data, ps = k[11], k[12]
                e, pr = entropy_printable(data[ps:ps + min(pl, PAYLOAD_WIN)])
                st.update(first_payload_len=pl, first_payload_ent=e, first_payload_print=pr,
                          first_payload_dir=1 if fwd else 2)


class GT:
    keys = ("iat_mean", "iat_std", "iat_min", "iat_max", "fwd_iat_mean", "first_resp_lat", "dir_switches")

    @staticmethod
    def update(st, k, fwd, first, ts=None):
        if first:
            st["_t"] = [ts, ts, 0, 0.0, 0.0, math.inf, 0.0, None, None, 0, -1.0, fwd, 0]
            # t0 last n sum sumsq min max ffirst flast nf firstresp lastdir switches
            t = st["_t"]
            if fwd:
                t[7] = t[8] = ts
                t[9] = 1
            else:
                t[10] = 0.0
            return
        t = st["_t"]
        dt = ts - t[1]
        t[1] = ts
        t[2] += 1
        t[3] += dt
        t[4] += dt * dt
        if dt < t[5]:
            t[5] = dt
        if dt > t[6]:
            t[6] = dt
        if fwd:
            if t[7] is None:
                t[7] = ts
            t[8] = ts
            t[9] += 1
        elif t[10] < 0:
            t[10] = ts - t[0]
        if fwd != t[11]:
            t[12] += 1
            t[11] = fwd

    @staticmethod
    def finalize(st):
        t = st["_t"]
        n = max(t[2], 1)
        m = t[3] / n
        st.update(iat_mean=m, iat_std=math.sqrt(max(t[4] / n - m * m, 0)) if t[2] else 0.0,
                  iat_min=t[5] if t[2] else 0.0, iat_max=t[6],
                  fwd_iat_mean=(t[8] - t[7]) / (t[9] - 1) if t[9] > 1 else 0.0,
                  first_resp_lat=t[10], dir_switches=t[12])


class GZ:
    keys = ("fwd_len_mean", "fwd_len_std", "fwd_len_min", "fwd_len_max", "bwd_len_mean", "bwd_len_std",
            "bwd_len_max", "win_fwd_first", "win_bwd_first", "thl_fwd_first", "ttl_bwd_first")

    @staticmethod
    def update(st, k, fwd, first):
        if first:
            st["_z"] = [0, 0.0, 0.0, math.inf, 0, 0, 0.0, 0.0, 0, None, None, None, None]
        z = st["_z"]
        ln = k[5]
        if fwd:
            z[0] += 1
            z[1] += ln
            z[2] += ln * ln
            z[3] = min(z[3], ln)
            z[4] = max(z[4], ln)
            if z[9] is None:
                z[9], z[11] = k[8], k[9]
        else:
            z[5] += 1
            z[6] += ln
            z[7] += ln * ln
            z[8] = max(z[8], ln)
            if z[10] is None:
                z[10], z[12] = k[8], k[6]

    @staticmethod
    def finalize(st):
        z = st["_z"]
        fm = z[1] / max(z[0], 1)
        bm = z[6] / max(z[5], 1)
        st.update(fwd_len_mean=fm, fwd_len_std=math.sqrt(max(z[2] / max(z[0], 1) - fm * fm, 0)),
                  fwd_len_min=z[3] if z[0] else 0, fwd_len_max=z[4], bwd_len_mean=bm,
                  bwd_len_std=math.sqrt(max(z[7] / max(z[5], 1) - bm * bm, 0)), bwd_len_max=z[8],
                  win_fwd_first=z[9] or 0, win_bwd_first=z[10] or 0, thl_fwd_first=z[11] or 0,
                  ttl_bwd_first=z[12] or 0)


class HostContext:
    """Group H: per-host sliding window, updated once per new flow."""
    keys = ("h_conns", "h_uniq_dst", "h_uniq_dport", "h_tcp_frac", "h_udp_frac", "h_icmp_frac",
            "h_proto_ent", "h_same_dport_frac", "h_same_dst_frac", "h_gap")

    def __init__(self, window=60.0):
        self.window = window
        self.hosts = {}

    def on_new_flow(self, ts, orig, resp, rport, proto):
        s = self.hosts.get(orig)
        if s is None:
            s = self.hosts[orig] = [deque(), Counter(), Counter(), Counter(), None]
        q, dsts, ports, protos, last = s
        while q and q[0][0] < ts - self.window:
            _, d, p, r = q.popleft()
            for c, kk in ((dsts, d), (ports, p), (protos, r)):
                c[kk] -= 1
                if not c[kk]:
                    del c[kk]
        m = len(q)
        if m:
            ent = -sum((v / m) * math.log2(v / m) for v in protos.values())
            out = (m, len(dsts), len(ports), protos.get(6, 0) / m, protos.get(17, 0) / m, protos.get(1, 0) / m,
                   ent, ports.get(rport, 0) / m, dsts.get(resp, 0) / m, min(ts - last, self.window))
        else:
            out = (0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, self.window)
        q.append((ts, resp, rport, proto))
        dsts[resp] += 1
        ports[rport] += 1
        protos[proto] += 1
        s[4] = ts
        return dict(zip(self.keys, out))


GROUP_IMPL = {"B": GB, "F": GF, "S": GS, "C": GC, "P": GP, "T": GT, "Z": GZ}
TS_GROUPS = {"C", "T"}


class StreamExtractor:
    """Online extractor: maintains per-flow state for the active groups only."""

    def __init__(self, groups, depth=None, flow_timeout=120.0):
        self.groups = [g for g in groups if g in GROUP_IMPL]
        self.use_h = "H" in groups
        self.hc = HostContext() if self.use_h else None
        self.depth = depth
        self.flows: dict = {}
        self.timeout = flow_timeout

    def key(self, k):
        src, dst, sp, dp, proto = k[0], k[1], k[2], k[3], k[4]
        if proto == 1:
            sp = dp = 0
        a, b = (src, sp), (dst, dp)
        return (a, b, proto) if a <= b else (b, a, proto)

    def packet(self, ts, k):
        """Process one decoded packet. Returns (flow_key, state, n) after the update."""
        fk = self.key(k)
        st = self.flows.get(fk)
        first = st is None or ts - st["_last"] > self.timeout
        if first:
            # Zeek's orientation rule: a first-seen SYN-ACK means we missed the SYN,
            # so the receiver of this packet is the originator
            synack = k[4] == 6 and (k[7] & SYN) and (k[7] & ACK)
            st = {"_orig": (k[1], k[3]) if synack else (k[0], k[2]), "_n": 0, "_ts0": ts}
            self.flows[fk] = st
            if self.use_h:
                o_ip, o_p = st["_orig"]
                r_ip, r_p = (k[1], k[3]) if (k[0], k[2]) == (o_ip, o_p) else (k[0], k[2])
                st.update(self.hc.on_new_flow(ts, o_ip, r_ip, 0 if k[4] == 1 else r_p, k[4]))
        st["_last"] = ts
        if self.depth is not None and st["_n"] >= self.depth:
            return fk, st, st["_n"]
        fwd = (k[0], k[2]) == st["_orig"] or (k[4] == 1 and k[0] == st["_orig"][0])
        for g in self.groups:
            impl = GROUP_IMPL[g]
            if g in TS_GROUPS:
                impl.update(st, k, fwd, first, ts)
            else:
                impl.update(st, k, fwd, first)
        st["_n"] += 1
        return fk, st, st["_n"]

    def features(self, st):
        for g in self.groups:
            fin = getattr(GROUP_IMPL[g], "finalize", None)
            if fin:
                fin(st)
        return st
