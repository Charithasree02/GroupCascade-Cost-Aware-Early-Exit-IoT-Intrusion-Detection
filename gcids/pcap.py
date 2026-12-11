"""Fast, dependency-free PCAP parser (base paper Sec. III-B, "fast protocol parsing").

Only the record-boundary walk is a Python loop; every header field is then
gathered with vectorised NumPy indexing over a memory-mapped capture, which
parses ~1-3 M packets/s on a laptop. The output is a flat per-packet table of
header metadata (the paper's "metadata ... less than one-tenth the size of the
original traffic").

Supported: libpcap (us / ns, both endiannesses) with link types Ethernet (1),
raw IPv4 (101 / 228) and Linux SLL (113). IPv4 only (IoT-23 contains no
meaningful IPv6 traffic); everything else is counted and dropped.
"""
from __future__ import annotations

import mmap
import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

# application-signature codes (DPI-lite on the first payload bytes)
APP_NONE, APP_HTTP, APP_TLS, APP_SSH, APP_DNS, APP_TELNET, APP_OTHER = range(7)
APP_NAMES = ["none", "http", "tls", "ssh", "dns", "telnet", "other"]

PAYLOAD_WIN = 32  # bytes inspected for payload statistics


@dataclass
class ParseStats:
    packets: int = 0
    ipv4: int = 0
    dropped_non_ipv4: int = 0
    dropped_truncated: int = 0
    seconds: float = 0.0
    bytes: int = 0
    extra: dict = field(default_factory=dict)


def _walk_records(mm, endian: str, start: int = 24):
    """Return record data offsets, caplens, origlens and timestamps (Python loop)."""
    n_est = max(len(mm) // 80, 16)
    off = np.empty(n_est, np.int64)
    cap = np.empty(n_est, np.int32)
    orig = np.empty(n_est, np.int32)
    tss = np.empty(n_est, np.int64)
    tsu = np.empty(n_est, np.int64)
    hdr = struct.Struct(endian + "IIII")
    unpack = hdr.unpack_from
    size = len(mm)
    pos = start
    i = 0
    while pos + 16 <= size:
        s, u, c, o = unpack(mm, pos)
        if pos + 16 + c > size:  # truncated final record
            break
        if i == len(off):
            grow = len(off)
            off = np.concatenate([off, np.empty(grow, np.int64)])
            cap = np.concatenate([cap, np.empty(grow, np.int32)])
            orig = np.concatenate([orig, np.empty(grow, np.int32)])
            tss = np.concatenate([tss, np.empty(grow, np.int64)])
            tsu = np.concatenate([tsu, np.empty(grow, np.int64)])
        off[i] = pos + 16
        cap[i] = c
        orig[i] = o
        tss[i] = s
        tsu[i] = u
        i += 1
        pos += 16 + c
    return off[:i], cap[:i], orig[:i], tss[:i], tsu[:i]


def _u8(buf, idx):
    return buf[idx].astype(np.int64)


def _be16(buf, idx):
    return (buf[idx].astype(np.int64) << 8) | buf[idx + 1]


def _be32(buf, idx):
    return ((buf[idx].astype(np.int64) << 24) | (buf[idx + 1].astype(np.int64) << 16)
            | (buf[idx + 2].astype(np.int64) << 8) | buf[idx + 3])


def _payload_stats(buf, start, avail):
    """Shannon entropy (bits/byte) and printable ratio over the first PAYLOAD_WIN bytes."""
    n = len(start)
    ent = np.zeros(n, np.float32)
    prn = np.zeros(n, np.float32)
    sig = np.full(n, APP_NONE, np.int8)
    has = avail > 0
    if not has.any():
        return ent, prn, sig
    ids = np.nonzero(has)[0]
    for chunk in np.array_split(ids, max(1, len(ids) // 500_000)):
        L = np.minimum(avail[chunk], PAYLOAD_WIN)
        cols = np.arange(PAYLOAD_WIN)
        idx = start[chunk, None] + cols[None, :]
        valid = cols[None, :] < L[:, None]
        idx = np.where(valid, idx, 0)
        win = buf[idx].astype(np.int16)
        win = np.where(valid, win, -1)
        # entropy via per-row byte histogram (sort + run lengths)
        srt = np.sort(win, axis=1)
        newrun = np.ones_like(srt, dtype=bool)
        newrun[:, 1:] = srt[:, 1:] != srt[:, :-1]
        # each run of equal sorted bytes is one histogram bin; count bins per row
        run_id = np.cumsum(newrun, axis=1)
        flat = (run_id + np.arange(len(chunk))[:, None] * (PAYLOAD_WIN + 1)).ravel()
        vflat = (srt >= 0).ravel()
        counts = np.bincount(flat[vflat], minlength=len(chunk) * (PAYLOAD_WIN + 1)).reshape(len(chunk), PAYLOAD_WIN + 1)
        p = counts / np.maximum(L[:, None], 1)
        with np.errstate(divide="ignore", invalid="ignore"):
            e = -np.nansum(np.where(p > 0, p * np.log2(p), 0.0), axis=1)
        ent[chunk] = e
        printable = ((win >= 32) & (win < 127)) | (win == 9) | (win == 10) | (win == 13)
        prn[chunk] = printable.sum(axis=1) / np.maximum(L, 1)
        b0, b1, b2, b3 = (win[:, k] for k in range(4))
        s = np.full(len(chunk), APP_OTHER, np.int8)
        http = ((b0 == ord("G")) & (b1 == ord("E")) & (b2 == ord("T"))) | \
               ((b0 == ord("P")) & (b1 == ord("O")) & (b2 == ord("S"))) | \
               ((b0 == ord("H")) & (b1 == ord("T")) & (b2 == ord("T")) & (b3 == ord("P"))) | \
               ((b0 == ord("H")) & (b1 == ord("E")) & (b2 == ord("A")))
        s[http] = APP_HTTP
        s[(b0 == 0x16) & (b1 == 0x03)] = APP_TLS
        s[(b0 == ord("S")) & (b1 == ord("S")) & (b2 == ord("H")) & (b3 == ord("-"))] = APP_SSH
        s[(b0 == 0xFF) & ((b1 >= 0xFB) & (b1 <= 0xFE))] = APP_TELNET  # IAC negotiation
        sig[chunk] = s
    return ent, prn, sig


def parse_pcap(path: str | Path) -> tuple[pd.DataFrame, ParseStats]:
    """Parse a libpcap file into a per-packet metadata DataFrame."""
    import time

    t0 = time.perf_counter()
    path = Path(path)
    st = ParseStats()
    with open(path, "rb") as fh:
        mm = mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)
        magic = mm[:4]
        if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1"):
            endian = "<"
        elif magic in (b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
            endian = ">"
        elif magic == b"\x0a\x0d\x0d\x0a":
            raise ValueError(f"{path}: pcapng not supported; convert with editcap -F pcap")
        else:
            raise ValueError(f"{path}: not a pcap file")
        nano = magic in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
        linktype = struct.unpack_from(endian + "I", mm, 20)[0]
        off, cap, orig, tss, tsu = _walk_records(mm, endian)
        st.packets = len(off)
        st.bytes = len(mm)
        buf = np.frombuffer(mm, dtype=np.uint8)
        # pad guard: clip every gather index into the buffer, validate with caplen afterwards
        last = len(buf) - 1

        def g8(idx):
            return _u8(buf, np.minimum(idx, last))

        def g16(idx):
            return _be16(buf, np.minimum(idx, last - 1))

        def g32(idx):
            return _be32(buf, np.minimum(idx, last - 3))

        if linktype == 1:  # Ethernet (+ single 802.1Q tag)
            et = g16(off + 12)
            vlan = et == 0x8100
            l3 = off + 14 + 4 * vlan
            et = np.where(vlan, g16(off + 16), et)
            is_ip = et == 0x0800
        elif linktype == 113:  # Linux cooked
            et = g16(off + 14)
            l3 = off + 16
            is_ip = et == 0x0800
        elif linktype in (101, 228, 12):
            l3 = off.copy()
            is_ip = (g8(l3) >> 4) == 4
        else:
            raise ValueError(f"{path}: unsupported linktype {linktype}")
        l3len = cap - (l3 - off)
        is_ip &= (l3len >= 20) & ((g8(l3) >> 4) == 4)
        st.dropped_non_ipv4 = int((~is_ip).sum())
        keep = np.nonzero(is_ip)[0]
        off, cap, orig, tss, tsu, l3 = off[keep], cap[keep], orig[keep], tss[keep], tsu[keep], l3[keep]
        ts = tss + tsu / (1e9 if nano else 1e6)
        ihl = (g8(l3) & 0x0F) * 4
        ip_len = g16(l3 + 2)
        ip_id = g16(l3 + 4)
        fword = g16(l3 + 6)
        frag = fword & 0x1FFF
        more_frags = (fword & 0x2000) > 0
        ttl = g8(l3 + 8)
        proto = g8(l3 + 9)
        src = g32(l3 + 12)
        dst = g32(l3 + 16)
        l4 = l3 + ihl
        capend = off + cap
        l4avail = capend - l4
        first_frag = frag == 0
        tcp = (proto == 6) & first_frag & (l4avail >= 20)
        udp = (proto == 17) & first_frag & (l4avail >= 8)
        icmp = (proto == 1) & (l4avail >= 2)
        sport = np.where(tcp | udp, g16(l4), 0)
        dport = np.where(tcp | udp, g16(l4 + 2), 0)
        # Zeek convention: ICMP type/code in the port slots
        sport = np.where(icmp, g8(l4), sport)
        dport = np.where(icmp, g8(l4 + 1), dport)
        thl = np.where(tcp, (g8(l4 + 12) >> 4) * 4, 0)
        flags = np.where(tcp, g8(l4 + 13), 0)
        win = np.where(tcp, g16(l4 + 14), 0)
        # IP fragment reassembly (ports only): non-first fragments inherit the
        # ports of the first fragment with the same (src, dst, proto, IP-ID)
        nonfirst = frag > 0
        if nonfirst.any():
            def fkey(m):
                with np.errstate(over="ignore"):
                    return (src[m].astype(np.uint64) * np.uint64(0x9E3779B97F4A7C15)) ^ \
                           (dst[m].astype(np.uint64) * np.uint64(0xC2B2AE3D27D4EB4F)) ^ \
                           ((proto[m].astype(np.uint64) << np.uint64(16)) | ip_id[m].astype(np.uint64))
            firsts = (frag == 0) & more_frags
            fi = np.flatnonzero(firsts)
            ni = np.flatnonzero(nonfirst)
            left = pd.DataFrame({"ts": ts[ni], "key": fkey(nonfirst), "i": ni}).sort_values("ts")
            right = pd.DataFrame({"ts": ts[fi], "key": fkey(firsts), "j": fi}).sort_values("ts")
            m = pd.merge_asof(left, right, on="ts", by="key", direction="backward", tolerance=30.0)
            m = m.dropna(subset=["j"])
            i_, j_ = m["i"].to_numpy(), m["j"].to_numpy().astype(np.int64)
            sport = sport.copy()
            dport = dport.copy()
            sport[i_], dport[i_] = sport[j_], dport[j_]
            st.extra["fragments"] = int(len(ni))
            st.extra["fragments_reassembled"] = int(len(i_))
        l4hdr = np.where(tcp, thl, np.where(udp, 8, np.where(icmp, 8, 0)))
        plen = np.clip(ip_len - ihl - l4hdr, 0, None)
        pstart = l4 + l4hdr
        pavail = np.clip(np.minimum(plen, capend - pstart), 0, None)
        ent, prn, sig = _payload_stats(buf, pstart, pavail)
        dns = udp & ((sport == 53) | (dport == 53) | (sport == 5353) | (dport == 5353))
        sig = np.where(dns & (plen > 0), APP_DNS, sig).astype(np.int8)
        df = pd.DataFrame({
            "ts": ts,
            "src": src.astype(np.uint32), "dst": dst.astype(np.uint32),
            "sport": sport.astype(np.uint16), "dport": dport.astype(np.uint16),
            "proto": proto.astype(np.uint8),
            "ip_len": np.minimum(ip_len, 65535).astype(np.uint16),
            "wire_len": orig.astype(np.int32),
            "ttl": ttl.astype(np.uint8), "ihl": ihl.astype(np.uint8),
            "flags": flags.astype(np.uint8), "win": win.astype(np.uint16), "thl": thl.astype(np.uint8),
            "plen": np.minimum(plen, 65535).astype(np.uint16),
            "p_ent": ent, "p_print": prn, "app": sig,
        })
        del buf
        mm.close()
    st.ipv4 = len(df)
    st.seconds = time.perf_counter() - t0
    return df, st


def ip_to_int(s: pd.Series) -> np.ndarray:
    """Vectorised dotted-quad -> uint32 (for Zeek logs)."""
    parts = s.str.split(".", expand=True)
    ok = parts.notna().all(axis=1) & (parts.shape[1] == 4)
    out = np.zeros(len(s), np.int64)
    if parts.shape[1] == 4:
        p = parts[ok].astype(np.int64).to_numpy()
        out[ok.to_numpy()] = (p[:, 0] << 24) | (p[:, 1] << 16) | (p[:, 2] << 8) | p[:, 3]
    return out.astype(np.uint32), ok.to_numpy()
