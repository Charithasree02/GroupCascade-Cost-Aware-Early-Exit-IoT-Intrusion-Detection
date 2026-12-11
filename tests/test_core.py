"""Unit tests on hand-crafted packets with known ground truth (no dataset needed)."""
import struct

import numpy as np
import pandas as pd
import pytest

from gcids.cascade import CostModel, GroupCascade
from gcids.data import Dataset, temporal_split
from gcids.features import ACK, FIN, PSH, RST, SYN, host_context, merge_sessions, session_features, sessionize
from gcids.groups import ALL_GROUPS, GROUPS, features_of
from gcids.pcap import APP_HTTP, parse_pcap

A, B, C = "10.0.0.1", "10.0.0.2", "10.0.0.3"


def ip2b(s):
    return bytes(int(x) for x in s.split("."))


def eth_ip(src, dst, proto, l4, ttl=64, ident=1, frag=0, mf=False, total=None):
    ip_len = 20 + len(l4) if total is None else total
    fw = (0x2000 if mf else 0) | frag
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, ip_len, ident, fw, ttl, proto, 0, ip2b(src), ip2b(dst))
    return b"\x00" * 12 + b"\x08\x00" + ip + l4


def tcp(sp, dp, flags, payload=b"", win=1024):
    return struct.pack("!HHIIBBHHH", sp, dp, 0, 0, 5 << 4, flags, win, 0, 0) + payload


def udp(sp, dp, payload=b""):
    return struct.pack("!HHHH", sp, dp, 8 + len(payload), 0) + payload


def write_pcap(path, pkts):
    with open(path, "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
        for ts, data in pkts:
            s = int(ts)
            f.write(struct.pack("<IIII", s, int(round((ts - s) * 1e6)), len(data), len(data)))
            f.write(data)


@pytest.fixture
def handshake_pcap(tmp_path):
    http = b"GET / HTTP/1.1\r\nHost: x\r\n\r\n"
    pkts = [
        (100.0, eth_ip(A, B, 6, tcp(40000, 80, SYN))),
        (100.1, eth_ip(B, A, 6, tcp(80, 40000, SYN | ACK), ttl=128)),
        (100.2, eth_ip(A, B, 6, tcp(40000, 80, ACK))),
        (100.3, eth_ip(A, B, 6, tcp(40000, 80, PSH | ACK, http))),
        (100.5, eth_ip(B, A, 6, tcp(80, 40000, FIN | ACK), ttl=128)),
        (100.6, eth_ip(A, B, 6, tcp(40000, 80, FIN | ACK))),
        (101.0, eth_ip(A, C, 17, udp(5000, 53, b"\x12\x34" + b"\x00" * 10))),
        (101.0, eth_ip(A, C, 6, tcp(40001, 23, SYN))),  # unanswered SYN -> S0
        (102.0, eth_ip(A, B, 6, tcp(40002, 22, SYN))),
        (102.1, eth_ip(B, A, 6, tcp(22, 40002, RST | ACK))),  # rejected -> REJ
    ]
    p = tmp_path / "t.pcap"
    write_pcap(p, pkts)
    return p


def test_parser_fields(handshake_pcap):
    pk, st = parse_pcap(handshake_pcap)
    assert st.packets == 10 and len(pk) == 10
    assert pk["sport"].iloc[0] == 40000 and pk["dport"].iloc[0] == 80
    assert pk["flags"].iloc[1] == SYN | ACK and pk["ttl"].iloc[1] == 128
    assert pk["plen"].iloc[3] == 27 and pk["app"].iloc[3] == APP_HTTP
    assert pk["proto"].iloc[6] == 17 and pk["plen"].iloc[6] == 12


def test_session_features_and_states(handshake_pcap):
    pk, _ = parse_pcap(handshake_pcap)
    sid, fwd, meta = sessionize(pk)
    assert len(meta) == 4
    f = session_features(pk, sid, fwd, None).set_index("sid")
    by_port = {int(r.resp_port): r for _, r in f.iterrows()}
    http = by_port[80]
    assert http.fwd_pkts == 4 and http.bwd_pkts == 2
    assert http.fwd_syn == 1 and http.bwd_synack == 1 and http.fwd_psh == 1
    assert http.state == 3  # SF: established and closed by FIN from both sides
    assert http.handshake_ok == 1 and http.first_payload_len == 27 and http.app_first == APP_HTTP
    assert abs(http.duration - 0.6) < 1e-6 and abs(http.first_resp_lat - 0.1) < 1e-6
    assert http.ttl_bwd_first == 128
    assert by_port[23].state == 0       # S0
    assert by_port[22].state == 1       # REJ
    assert by_port[53].state == 8 and by_port[53].app_first == 4  # one-way UDP, DNS


def test_depth_truncation(handshake_pcap):
    pk, _ = parse_pcap(handshake_pcap)
    sid, fwd, _ = sessionize(pk)
    f1 = session_features(pk, sid, fwd, 1).set_index("sid")
    f3 = session_features(pk, sid, fwd, 3).set_index("sid")
    s = f1.index[f1.resp_port == 80][0]
    assert f1.loc[s, "n_used"] == 1 and f1.loc[s, "bwd_pkts"] == 0 and f1.loc[s, "state"] == 0
    assert f3.loc[s, "n_used"] == 3 and f3.loc[s, "state"] == 2  # S1 after the handshake
    assert f1.loc[s, "t_detect"] == 0


def test_ip_fragments_inherit_ports(tmp_path):
    big = udp(1234, 80, b"x" * 40)
    pkts = [(1.0, eth_ip(A, B, 17, big[:24], ident=7, mf=True, total=20 + len(big))),
            (1.0001, eth_ip(A, B, 17, big[24:], ident=7, frag=3, total=20 + len(big) - 24))]
    p = tmp_path / "f.pcap"
    write_pcap(p, pkts)
    pk, st = parse_pcap(p)
    assert st.extra["fragments_reassembled"] == 1
    assert list(pk["sport"]) == [1234, 1234] and list(pk["dport"]) == [80, 80]


def test_host_context_is_causal():
    meta = pd.DataFrame({"ts": [0.0, 1.0, 2.0, 100.0], "orig_h": [1, 1, 1, 1], "resp_h": [2, 3, 4, 5],
                         "id.resp_p": [80, 81, 82, 83], "proto_num": [6, 6, 17, 6]})
    h = host_context(meta, window=60)
    assert list(h["h_conns"]) == [0, 1, 2, 0]          # only *earlier* flows, inside the window
    assert h["h_uniq_dst"].iloc[2] == 2 and h["h_gap"].iloc[3] == 60
    # future flows never influence the past
    h2 = host_context(meta.iloc[:2], window=60)
    np.testing.assert_array_equal(h2.to_numpy(), h.iloc[:2].to_numpy())


def test_merge_sessions_keeps_first_k():
    meta = pd.DataFrame({"orig_h": [1] * 4, "id.orig_p": [5] * 4, "resp_h": [2] * 4, "id.resp_p": [80] * 4,
                         "proto_num": [6] * 4, "ts": [0.0, 10.0, 20.0, 200.0]})
    assert merge_sessions(meta, t_gap=60, k=1).tolist() == [True, False, False, True]
    assert merge_sessions(meta, t_gap=60, k=2).tolist() == [True, True, False, True]


def test_temporal_split_never_trains_on_future():
    meta = pd.DataFrame({"capture": ["a"] * 10 + ["b"] * 10, "cls": (["x"] * 5 + ["y"] * 5) * 2,
                         "ts": np.r_[np.arange(10.0), np.arange(10.0)]})
    tr, te = temporal_split(meta, test=0.4)
    for (_, g) in meta.groupby(["capture", "cls"]):
        gtr, gte = g.index.intersection(tr), g.index.intersection(te)
        assert meta.loc[gtr, "ts"].max() < meta.loc[gte, "ts"].min()


def _toy_dataset(n=1200, seed=0):
    """Class is visible from B at depth 1 for 2/3 of the flows, needs C at full depth otherwise."""
    rng = np.random.default_rng(seed)
    y = rng.choice(["Benign", "Scan", "Flood"], n)
    X = {}
    for d in ["1", "2", "3", "5", "8", "all"]:
        df = pd.DataFrame(rng.normal(size=(n, len(features_of([g for g in ALL_GROUPS if g != "H"])))),
                          columns=features_of([g for g in ALL_GROUPS if g != "H"]))
        easy = np.arange(n) % 3 != 0
        df["resp_port"] = np.where(easy, np.where(y == "Scan", 23, np.where(y == "Flood", 80, 443)), 0)
        if d == "all":
            df["fwd_pkts"] = np.where(y == "Flood", 100, np.where(y == "Scan", 1, 10))
        df["t_detect"] = 0.0 if d == "1" else 1.0
        df["n_used"] = 10
        X[d] = df
    H = pd.DataFrame(rng.normal(size=(n, 10)), columns=GROUPS["H"]["features"])
    meta = pd.DataFrame({"cls": y, "capture": "toy", "ts": np.arange(n, dtype=float)})
    return Dataset(meta, X, H, {d: X[d]["t_detect"].to_numpy() for d in X}, np.full(n, 10)), y


def test_cascade_exits_early_when_confident():
    ds, y = _toy_dataset()
    cost = CostModel({g: 1.0 for g in "BFSCPTZ"}, 5.0, 0.5)
    gc = GroupCascade(cost, search_rows=2000).fit(ds, y, log=lambda *_: None)
    p, ex, c, d = gc.predict(ds)
    assert (p == y).mean() > 0.95
    assert (ex == 0).mean() > 0.4            # easy flows leave at the cheapest stage
    full = cost.extract(tuple("BFSCPTZH"), "all", ds.n_pkts).mean()
    assert c.mean() < full
