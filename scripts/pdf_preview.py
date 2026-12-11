"""Render a PDF to page images and 3-up contact sheets for layout review.

    python scripts/pdf_preview.py paper.pdf out_dir [dpi]
"""
import sys
from pathlib import Path

import pymupdf
from PIL import Image

pdf, out = Path(sys.argv[1]), Path(sys.argv[2])
dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 80
out.mkdir(parents=True, exist_ok=True)
for f in out.glob("*.png"):
    f.unlink()
doc = pymupdf.open(pdf)
pages = []
for i, p in enumerate(doc, 1):
    fn = out / f"p{i:02d}.png"
    p.get_pixmap(dpi=dpi).save(fn)
    pages.append(Image.open(fn))
w, h = pages[0].size
for k in range(0, len(pages), 3):
    sheet = Image.new("RGB", (w * 3, h), "white")
    for j, im in enumerate(pages[k:k + 3]):
        sheet.paste(im, (j * w, 0))
    sheet.save(out / f"sheet{k // 3 + 1}.png")
print(f"{len(pages)} pages -> {out}")
