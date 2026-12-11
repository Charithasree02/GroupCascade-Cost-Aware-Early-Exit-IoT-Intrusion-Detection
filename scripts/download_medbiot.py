"""Download MedBIoT fine-grained raw captures (one of the base paper's datasets).

Malware captures: all bots x {C&C, spread} x devices. Normal captures: the
Mirai/Torii legitimate sessions of every device plus the BashLite 'light'
legitimate capture (the other BashLite legitimate files are 0.7-1.5 GB each).

    python scripts/download_medbiot.py
"""
from __future__ import annotations

import concurrent.futures as cf
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from download_iot23 import download  # noqa: E402

BASE = "https://cs.taltech.ee/research/data/medbiot/fine-grained/raw_dataset/"
NORMAL_KEEP = re.compile(r"^(mirai_leg_|torii_leg_|bashlite_leg_light)")


def files(sub):
    html = urllib.request.urlopen(BASE + sub, timeout=60).read().decode()
    return re.findall(r'<a href="([^"/]+\.pcap)">', html)


def main():
    root = Path("data/raw/medbiot")
    jobs = [(BASE + "malware/" + f, root / "malware" / f) for f in files("malware/")]
    jobs += [(BASE + "normal/" + f, root / "normal" / f) for f in files("normal/") if NORMAL_KEEP.match(f)]
    print(f"{len(jobs)} files", flush=True)
    with cf.ThreadPoolExecutor(6) as ex:
        futs = [ex.submit(download, u, p) for u, p in jobs]
        for f in cf.as_completed(futs):
            try:
                p = f.result()
                print(f"done {p.name} {p.stat().st_size / 1e6:.1f} MB", flush=True)
            except Exception as e:
                print(f"FAILED {e}", flush=True)
    print("ALL DOWNLOADS COMPLETE", flush=True)


if __name__ == "__main__":
    main()
