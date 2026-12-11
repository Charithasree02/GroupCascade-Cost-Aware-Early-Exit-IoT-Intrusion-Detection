"""Build a Word version of the paper from the LaTeX sources (needs: pip install pypandoc_binary).

    python scripts/build_docx.py      ->  paper/GroupCascade_paper_draft.docx
The LaTeX sources (paper/main.tex) remain the reference version for submission (e.g. Overleaf).
"""
import re
from pathlib import Path

import pypandoc

PAPER = Path(__file__).resolve().parent.parent / "paper"


def inline(name: str) -> str:
    s = (PAPER / name).read_text(encoding="utf-8")
    return re.sub(r"\\input\{(\w+)\}", lambda m: inline(m.group(1) + ".tex"), s)


def main():
    s = inline("main.tex")
    s = s.replace(r"\graphicspath{{../figures/}}", "")
    s = re.sub(r"\\includegraphics\[[^\]]*\]\{([^}]+)\.pdf\}",
               lambda m: r"\includegraphics[width=6in]{../figures/" + m.group(1) + ".png}", s)
    s = re.sub(r"\\resizebox\{[^}]*\}\{!\}\{%", "{", s)  # pandoc does not parse \resizebox
    # pandoc leaves table references unresolved: number tables in order of appearance (IEEE roman)
    roman = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
    labels = re.findall(r"\\label\{(tab:[^}]+)\}", s)
    for i, lab in enumerate(labels):
        s = s.replace(r"\ref{" + lab + "}", roman[i])
    s = re.sub(r"(\\begin\{table\*?\}.*?\\caption\{)",
               lambda m, it=iter(roman): m.group(1) + "TABLE " + next(it) + ": ", s, flags=re.S)
    # simple inline math that pandoc drops inside captions/tables -> Unicode
    for a, b in ((r"$\pm$", "±"), (r"$\mu$", "µ"), (r"$7.9\times10^5$", "7.9×10⁵"),
                 (r"$2.7\times10^5$", "2.7×10⁵"), (r"$1.0\times10^5$", "1.0×10⁵"), (r"$8\times10^5$", "8×10⁵"),
                 (r"$\ge$", "≥"), (r"$\le$", "≤"), (r"$\times$", "×"), (r"$^\dagger$", "†"), (r"$^\ddagger$", "‡"),
                 (r"F1$>$", "F1>"), (r"$>$", ">"), (r"$<10^{-140}$", "< 10⁻¹⁴⁰"), (r"$\approx$", "≈")):
        s = s.replace(a, b)
    tmp = PAPER / "_combined.tex"
    tmp.write_text(s, encoding="utf-8")
    out = PAPER / "GroupCascade_paper_draft.docx"
    pypandoc.convert_file(str(tmp), "docx", outputfile=str(out),
                          extra_args=["--citeproc", f"--bibliography={PAPER / 'refs.bib'}",
                                      f"--resource-path={PAPER}", "--number-sections"],
                          cworkdir=str(PAPER))
    tmp.unlink()
    print("wrote", out)


if __name__ == "__main__":
    main()
