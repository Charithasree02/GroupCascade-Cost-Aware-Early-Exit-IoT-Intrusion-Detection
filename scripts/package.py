"""Package the project for hand-over.

    python scripts/package.py
-> ../GroupCascade_complete_project.zip   code, results, figures, outputs, paper, slides, model,
                                         and the small IoT-23 captures needed for the demo/tests
-> ../GroupCascade_processed_features.zip extracted features of all captures (lets every experiment
                                         run without downloading the 2.7 GB of raw PCAPs)
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = "iot-groupcascade"
SKIP_DIRS = {"__pycache__", ".pytest_cache", "node_modules", "render", "logs", "overleaf", "processed"}  # report/ is included
SKIP_FILES = {"package-lock.json", "GroupCascade_paper.pdf", "GroupCascade_paper_draft_word.pdf",
              "_combined.tex", "capture.pcap.xz"}
# raw captures shipped with the project (small, or needed for the demo / consistency test)
KEEP_RAW = {"CTU-Honeypot-Capture-4-1", "CTU-Honeypot-Capture-7-1_Somfy-01", "CTU-IoT-Malware-Capture-8-1",
            "CTU-IoT-Malware-Capture-20-1", "CTU-IoT-Malware-Capture-21-1", "CTU-IoT-Malware-Capture-42-1",
            "CTU-IoT-Malware-Capture-34-1"}


def wanted(p: Path) -> bool:
    rel = p.relative_to(ROOT)
    parts = set(rel.parts)
    if parts & SKIP_DIRS or p.name in SKIP_FILES or p.name.startswith("~$") or p.suffix in (".pyc",):
        return False
    if rel.parts[0] == "data":
        return len(rel.parts) > 3 and rel.parts[1] == "raw" and rel.parts[2] == "iot23" and rel.parts[3] in KEEP_RAW
    if p.suffix == ".zip" and rel.parts[0] != TOP and p.name != "GroupCascade_overleaf.zip":
        return False
    return True


def main():
    out = ROOT.parent / "GroupCascade_complete_project.zip"
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(ROOT.rglob("*")):
            if p.is_file() and wanted(p):
                z.write(p, f"{TOP}/{p.relative_to(ROOT).as_posix()}")
                n += 1
    print(f"{out.name}: {n} files, {out.stat().st_size / 1e6:.0f} MB")
    feat = ROOT.parent / "GroupCascade_processed_features.zip"
    n = 0
    with zipfile.ZipFile(feat, "w", zipfile.ZIP_STORED) as z:  # parquet is already compressed
        for p in sorted((ROOT / "data" / "processed").rglob("*")):
            if p.is_file():
                z.write(p, f"{TOP}/{p.relative_to(ROOT).as_posix()}")
                n += 1
    print(f"{feat.name}: {n} files, {feat.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
