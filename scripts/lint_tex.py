"""Static checks for the LaTeX sources (no TeX installation needed):
undefined references, missing citations, non-ASCII characters, missing figure files, brace balance.

    python scripts/lint_tex.py [paper_dir]
"""
import re
import sys
from pathlib import Path

d = Path(sys.argv[1] if len(sys.argv) > 1 else "paper")
files = [f for f in sorted(d.glob("*.tex")) if not f.name.startswith(("tables_auto", "_"))]
src = {f.name: f.read_text(encoding="utf-8") for f in files}
s = "\n".join(src.values())
labels = set(re.findall(r"\\label\{([^}]+)\}", s))
refs = set(re.findall(r"\\ref\{([^}]+)\}", s))
bib = (d / "refs.bib").read_text(encoding="utf-8")
keys = set(re.findall(r"@\w+\{([^,]+),", bib))
cites = {k.strip() for c in re.findall(r"\\cite\{([^}]+)\}", s) for k in c.split(",")}
problems = 0
for name, items in (("undefined refs", refs - labels), ("missing citations", cites - keys)):
    if items:
        problems += 1
        print(name, sorted(items))
print("unused labels", sorted(labels - refs))
print("uncited bib entries", sorted(keys - cites))
gp = re.search(r"\\graphicspath\{\{([^}]*)\}\}", s)
base = d / (gp.group(1) if gp else "")
for fig in re.findall(r"\\includegraphics\[[^\]]*\]\{([^}]+)\}", s):
    if not (base / fig).exists():
        problems += 1
        print("missing figure", base / fig)
for name, t in src.items():
    for i, line in enumerate(t.splitlines(), 1):
        if re.search(r"[^\x00-\x7F]", line):
            problems += 1
            print("non-ASCII", name, i, line.strip()[:90])
    body = re.sub(r"\\[{}]", "", re.sub(r"(?<!\\)%.*", "", t))
    if body.count("{") != body.count("}"):
        problems += 1
        print("unbalanced braces", name, body.count("{"), body.count("}"))
    if t.count("$") % 2:
        problems += 1
        print("odd number of $ in", name)
print("OK" if not problems else f"{problems} problem(s)")
