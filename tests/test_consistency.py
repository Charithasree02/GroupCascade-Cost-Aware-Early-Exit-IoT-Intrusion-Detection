"""Streaming (online) and vectorised (offline) extractors must agree.

Uses a real IoT-23 capture when present (skipped otherwise).
"""
from pathlib import Path

import numpy as np
import pytest

from gcids.features import assign_packets, session_features
from gcids.groups import GROUPS, features_of
from gcids.labels import endpoint_key, read_conn_labeled
from gcids.pcap import parse_pcap
from gcids.stream import StreamExtractor, decode, iter_pcap

CAP = Path("data/raw/iot23/CTU-IoT-Malware-Capture-42-1")


def _pcap():
    p = sorted(CAP.glob("*.pcap"))
    return p[0] if p else None


@pytest.mark.skipif(_pcap() is None, reason="IoT-23 capture 42-1 not downloaded")
@pytest.mark.parametrize("depth", [1, 3, 8, None])
def test_stream_matches_vectorised(depth):
    pcap = _pcap()
    pk, _ = parse_pcap(pcap)
    conns = read_conn_labeled(CAP / "conn.log.labeled")
    sid, fwd = assign_packets(pk, conns)
    vec = session_features(pk, sid, fwd, depth).set_index("sid")
    # stream: one flow per Zeek connection here (no long idle gaps in this capture)
    groups = [g for g in GROUPS if g != "H"]
    ex = StreamExtractor(groups, depth=depth, flow_timeout=1e9)
    for ts, data in iter_pcap(pcap):
        k = decode(data)
        if k is not None:
            ex.packet(ts, k)
    # map stream flows to Zeek sessions through the first packet's timestamp
    ts0 = {round(st["_ts0"], 6): ex.features(st) for st in ex.flows.values()}
    cols = features_of(groups)
    # only connections whose 5-tuple is unique: there both sessionisers must agree exactly
    icmp = conns["proto_num"].to_numpy() == 1
    key = endpoint_key(conns["orig_h"], np.where(icmp, 0, conns["id.orig_p"]), conns["resp_h"],
                       np.where(icmp, 0, conns["id.resp_p"]), conns["proto_num"])
    uniq, cnt = np.unique(key, return_counts=True)
    single = set(uniq[cnt == 1].tolist())
    vec = vec[[key[s] in single for s in vec.index]]
    checked = 0
    for s, row in vec.sample(min(400, len(vec)), random_state=0).iterrows():
        t = round(conns["ts"].iloc[s], 6)
        st = ts0.get(t)
        assert st is not None and st["_n"] == row["n_used"]
        if st["_orig"][0] != conns["orig_h"].iloc[s]:
            continue  # Zeek used a port-based orientation heuristic we do not replicate
        got = np.array([float(st[c]) for c in cols])
        np.testing.assert_allclose(got, row[cols].to_numpy(float), rtol=1e-3, atol=1e-3)
        checked += 1
    assert checked > 0.9 * min(400, len(vec))
