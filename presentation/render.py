"""Render the deck's slides to PNG with Microsoft PowerPoint (COM) for visual QA, and export a PDF.

    python render.py GroupCascade_presentation.pptx
"""
import sys
from pathlib import Path

import win32com.client

src = Path(sys.argv[1]).resolve()
out = src.parent / "render"
out.mkdir(exist_ok=True)
for f in out.glob("*.png"):
    f.unlink()
app = win32com.client.Dispatch("PowerPoint.Application")
pres = app.Presentations.Open(str(src), ReadOnly=True, Untitled=False, WithWindow=False)
try:
    for i, slide in enumerate(pres.Slides, 1):
        slide.Export(str(out / f"slide-{i:02d}.png"), "PNG", 1600, 900)
    pres.SaveAs(str(src.with_suffix(".pdf")), 32)  # ppSaveAsPDF
finally:
    pres.Close()
print(f"rendered {len(list(out.glob('*.png')))} slides to {out}; PDF -> {src.with_suffix('.pdf')}")
