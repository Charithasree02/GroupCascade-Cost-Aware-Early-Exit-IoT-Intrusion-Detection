"""Download the IoT-23 scenarios used in the experiments.

For every scenario we fetch the raw capture (.pcap or .pcap.xz) and the
Zeek ``conn.log.labeled`` ground-truth file. The Stratosphere server has no
login, so this script is fully reproducible.

Usage:
    python scripts/download_iot23.py                  # default (core) set
    python scripts/download_iot23.py --set extended   # adds the large Mirai/Okiru captures
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import lzma
import re
import shutil
import sys
import time
import urllib.request
from pathlib import Path

BASE = "https://mcfp.felk.cvut.cz/publicDatasets/IoT-23-Dataset/IndividualScenarios/"

# scenario -> (malware family / device, explicit pcap name or None for auto)
CORE = {
    "CTU-Honeypot-Capture-4-1": "Benign-PhilipsHue",
    "CTU-Honeypot-Capture-5-1": "Benign-AmazonEcho",
    "CTU-Honeypot-Capture-7-1": "Benign-SomfyLock",
    "CTU-IoT-Malware-Capture-1-1": "HideAndSeek",
    "CTU-IoT-Malware-Capture-3-1": "Muhstik",
    "CTU-IoT-Malware-Capture-8-1": "Hakai",
    "CTU-IoT-Malware-Capture-20-1": "Torii",
    "CTU-IoT-Malware-Capture-21-1": "Torii",
    "CTU-IoT-Malware-Capture-34-1": "Mirai",
    "CTU-IoT-Malware-Capture-42-1": "Trojan",
}
EXTENDED = {
    "CTU-IoT-Malware-Capture-48-1": "Mirai",
    "CTU-IoT-Malware-Capture-49-1": "Mirai",
    "CTU-IoT-Malware-Capture-36-1": "Okiru",
    "CTU-IoT-Malware-Capture-9-1": "Hajime",
}
SKIP_PCAP = re.compile(r"(only\d+|test\.pcap|telnet\.pcap)")


def fetch_text(url: str) -> str:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def listing(url: str) -> list[tuple[str, str]]:
    html = fetch_text(url)
    rows = re.findall(r'href="([^"?/][^"]*)".*?align="right">\s*([0-9.]+[KMG]?|-)\s*</td>', html)
    return rows


def download(url: str, dest: Path, retries: int = 5) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(retries):
        try:
            start = tmp.stat().st_size if tmp.exists() else 0
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-"} if start else {})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "ab" if start else "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            tmp.rename(dest)
            return dest
        except Exception as e:  # network hiccup: resume
            print(f"  retry {attempt + 1} {dest.name}: {e}", flush=True)
            time.sleep(5)
    raise RuntimeError(f"failed: {url}")


def jobs_for(scenario: str, root: Path) -> list[tuple[str, Path]]:
    out = []
    url = BASE + scenario + "/"
    entries = listing(url)
    subdirs = [n for n, _ in entries if n.endswith("/") and n.startswith("Somfy")]
    # Somfy capture is split into sub-captures, each with its own pcap + bro/
    targets = [(url + s, root / f"{scenario}_{s.rstrip('/')}") for s in subdirs] or [(url, root / scenario)]
    for turl, tdir in targets:
        ents = listing(turl) if turl != url else entries
        pcaps = [n for n, _ in ents if (n.endswith(".pcap") or n.endswith(".pcap.xz")) and not SKIP_PCAP.search(n)]
        # a scenario sometimes ships several derived pcaps; the original is the dated one
        dated = [p for p in pcaps if re.match(r"\d{4}-\d{2}-\d{2}", p)]
        pcaps = dated[:1] or pcaps[:1]
        try:
            bro = [n for n, _ in listing(turl + "bro/")]
        except Exception:
            bro = []
        if "conn.log.labeled" not in bro or not pcaps:
            print(f"  skip {turl}: no labelled pcap", flush=True)
            continue  # unlabelled captures are useless for supervised evaluation
        # short local names: Windows MAX_PATH is easily exceeded by the original names
        local = "capture.pcap.xz" if pcaps[0].endswith(".xz") else "capture.pcap"
        out.append((turl + pcaps[0], tdir / local))
        out.append((turl + "bro/conn.log.labeled", tdir / "conn.log.labeled"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=["core", "extended"], default="core")
    ap.add_argument("--root", default="data/raw/iot23")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    root = Path(a.root)
    scen = dict(CORE)
    if a.set == "extended":
        scen.update(EXTENDED)
    jobs = []
    for s in scen:
        js = jobs_for(s, root)
        print(f"{s}: {[p.name for _, p in js]}", flush=True)
        jobs += js
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(download, u, p): p for u, p in jobs}
        for f in cf.as_completed(futs):
            p = f.result()
            print(f"done {p.parent.name}/{p.name} {p.stat().st_size / 1e6:.1f} MB", flush=True)
    for xz in root.rglob("*.pcap.xz"):
        out = xz.with_suffix("")
        if not out.exists():
            with lzma.open(xz) as fi, open(out, "wb") as fo:
                shutil.copyfileobj(fi, fo)
            print(f"decompressed {out}", flush=True)
    print("ALL DOWNLOADS COMPLETE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
