"""Feature-group registry.

Groups B, F, S, C, P follow the protocol-role grouping of the base paper
(Table IV: basic information, flags, transmission status, communication,
payload; F29-F33 live in C). Groups T, Z, H are added in this work.

``state`` is the per-flow state a streaming extractor must keep for the group,
used together with measured extraction time as the group's acquisition cost.
"""
from __future__ import annotations

GROUPS: dict[str, dict] = {
    "B": dict(name="Basic information", origin="paper",
              features=["proto", "orig_port", "resp_port", "resp_port_class", "ttl_first", "app_first"]),
    "F": dict(name="TCP flags", origin="paper",
              features=[f"{d}_{f}" for d in ("fwd", "bwd")
                        for f in ("syn", "synack", "ack", "psh", "fin", "finack", "rst", "rstack", "urg")]),
    "S": dict(name="Transmission status", origin="paper",
              features=["state", "handshake_ok", "resp_seen", "closed_fin", "closed_rst"]),
    "C": dict(name="Communication (F29-F33)", origin="paper",
              features=["duration", "fwd_pkts", "bwd_pkts", "fwd_bytes", "bwd_bytes", "pkt_ratio", "byte_ratio"]),
    "P": dict(name="Payload", origin="paper",
              features=["fwd_payload", "bwd_payload", "payload_pkts", "first_payload_len",
                        "first_payload_ent", "first_payload_print", "first_payload_dir"]),
    "T": dict(name="Timing", origin="new",
              features=["iat_mean", "iat_std", "iat_min", "iat_max", "fwd_iat_mean", "first_resp_lat", "dir_switches"]),
    "Z": dict(name="Size / header shape", origin="new",
              features=["fwd_len_mean", "fwd_len_std", "fwd_len_min", "fwd_len_max", "bwd_len_mean",
                        "bwd_len_std", "bwd_len_max", "win_fwd_first", "win_bwd_first", "thl_fwd_first", "ttl_bwd_first"]),
    "H": dict(name="Causal host context", origin="new",
              features=["h_conns", "h_uniq_dst", "h_uniq_dport", "h_tcp_frac", "h_udp_frac", "h_icmp_frac",
                        "h_proto_ent", "h_same_dport_frac", "h_same_dst_frac", "h_gap"]),
}

ALL_GROUPS = list(GROUPS)
PAPER_GROUPS = [g for g, d in GROUPS.items() if d["origin"] == "paper"]
# identifier-like features that can act as dataset shortcuts (audited separately)
SHORTCUT_FEATURES = ["orig_port", "resp_port", "resp_port_class", "ttl_first", "ttl_bwd_first"]
CATEGORICAL = ["proto", "resp_port_class", "app_first", "state", "first_payload_dir"]


def features_of(groups) -> list[str]:
    out: list[str] = []
    for g in groups:
        out.extend(GROUPS[g]["features"])
    return out


def group_of(feature: str) -> str:
    for g, d in GROUPS.items():
        if feature in d["features"]:
            return g
    raise KeyError(feature)
