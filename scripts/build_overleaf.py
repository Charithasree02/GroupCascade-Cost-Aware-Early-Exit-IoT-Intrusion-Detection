"""Assemble a self-contained Overleaf project (IEEEtran) and zip it.

    python scripts/build_overleaf.py  ->  overleaf/  and  GroupCascade_overleaf.zip
Overleaf: New Project -> Upload Project -> choose the zip -> Recompile (pdfLaTeX).
"""
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "paper"
OUT = ROOT / "overleaf"


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "figures").mkdir(parents=True)
    texs = ["main.tex", "abstract.tex", "intro.tex", "method.tex", "results_a.tex", "results_b.tex",
            "discussion.tex", "appendix.tex"]
    figs = set()
    for t in texs:
        s = (SRC / t).read_text(encoding="utf-8")
        if t == "main.tex":
            s = s.replace(r"\graphicspath{{../figures/}}", r"\graphicspath{{figures/}}")
        figs.update(re.findall(r"\\includegraphics\[[^\]]*\]\{([^}]+)\}", s))
        (OUT / t).write_text(s, encoding="utf-8")
    shutil.copy(SRC / "refs.bib", OUT / "refs.bib")
    for f in sorted(figs):
        for ext in (".pdf", ".png"):  # vector PDF is used by LaTeX; 600-dpi PNG kept for slides/Word
            src = ROOT / "figures" / Path(f).with_suffix(ext)
            dst = OUT / "figures" / Path(f).with_suffix(ext)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
    (OUT / "README.txt").write_text(
        "GroupCascade paper / project report (IEEE Transactions template, IEEEtran).\n"
        "Overleaf: New Project -> Upload Project -> select GroupCascade_overleaf.zip.\n"
        "Compiler: pdfLaTeX (Menu -> Settings). Main document: main.tex.\n"
        "Before submitting, fill in the [DEPARTMENT], [INSTITUTION], [CITY], [E-MAIL] and\n"
        "[FACULTY NAME] placeholders in main.tex.\n", encoding="utf-8")
    zp = ROOT / "GroupCascade_overleaf.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(OUT).as_posix())  # files at the zip root, as Overleaf expects
    print(f"{len(figs)} figures; wrote {zp} ({zp.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
