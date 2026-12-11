"""Build the final submission zip (report, presentation, video, code) in the user's Downloads folder.

    python scripts/make_submission_zip.py
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from package import wanted  # same selection as the complete-project zip (no raw datasets)

DL = Path.home() / "Downloads"
OUT = DL / "GroupCascade_Project_Submission.zip"
TOP = "GroupCascade_Project_Submission"

README = """GroupCascade: Cost-Aware Early-Exit Cascades for Lightweight IoT Intrusion Detection
Sravya Missula, Snigdha Jallipalli, Charitha Shree Jangam
Department of CSE, Amrita Vishwa Vidyapeetham, Amaravati

1_Report/
    GroupCascade_IEEE_report.pdf        final report (IEEE Transactions format, 9 pages)
    GroupCascade_report_overleaf.zip    LaTeX source - Overleaf: New Project > Upload Project
2_Presentation/
    GroupCascade_Project_Review.pptx    formal project-review slides
3_Video/
    Snigdha.mp4                         project video
4_Code/iot-groupcascade/
    gcids/       source code (parser, features, GroupCascade, experiments, live detector)
    scripts/     dataset download and reproduction scripts
    tests/       unit tests (python -m pytest -q)
    results/     all experiment results (CSV/JSON); results/tables.md = all tables
    figures/     all graphs (PNG + PDF)
    outputs/     terminal output of every run, incl. the live demo (see outputs/README.md)
    models/      trained demo model
    data/raw/    small IoT-23 captures for the demo; full datasets: scripts/download_*.py
    README.md    how to install and run

Quick start:  cd 4_Code/iot-groupcascade
              pip install -r requirements.txt
              python -m gcids.detect run --model models/groupcascade_iot23.pkl --pcap data/raw/iot23/CTU-IoT-Malware-Capture-34-1/capture.pcap
"""


def main():
    items = [
        (ROOT / "report" / "GroupCascade_IEEE_report.pdf", "1_Report/GroupCascade_IEEE_report.pdf"),
        (ROOT.parent / "GroupCascade_report_overleaf.zip", "1_Report/GroupCascade_report_overleaf.zip"),
        (ROOT / "presentation" / "GroupCascade_Project_Review.pptx", "2_Presentation/GroupCascade_Project_Review.pptx"),
        (DL / "Snigdha.mp4", "3_Video/Snigdha.mp4"),
    ]
    for src, _ in items:
        if not src.exists():
            raise FileNotFoundError(src)
    n = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{TOP}/README.txt", README)
        for src, arc in items:
            # already-compressed formats are stored as they are
            comp = zipfile.ZIP_STORED if src.suffix in (".mp4", ".zip", ".pptx") else zipfile.ZIP_DEFLATED
            z.write(src, f"{TOP}/{arc}", compress_type=comp)
            n += 1
        for p in sorted(ROOT.rglob("*")):
            if p.is_file() and wanted(p) and p.name != "GroupCascade_overleaf.zip" and p.parts[-2:] != ("presentation", "GroupCascade_presentation.pptx"):
                z.write(p, f"{TOP}/4_Code/iot-groupcascade/{p.relative_to(ROOT).as_posix()}")
                n += 1
    print(f"wrote {OUT} ({n} files, {OUT.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
