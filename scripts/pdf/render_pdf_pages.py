#!/usr/bin/env python3
"""用 PyMuPDF 把 PDF 指定页渲染为 PNG（支持加密 / JBIG2 扫描页）。

用法:
    python scripts/pdf/render_pdf_pages.py <pdf> <起始页> <结束页> <输出目录> [dpi]
页码为 1 起始（含两端），dpi 默认 150。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pymupdf


def main() -> int:
    if len(sys.argv) < 5:
        print(__doc__)
        return 1
    pdf_path = Path(sys.argv[1])
    start, end = int(sys.argv[2]), int(sys.argv[3])
    out_dir = Path(sys.argv[4])
    dpi = int(sys.argv[5]) if len(sys.argv) > 5 else 150
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(str(pdf_path))
    if doc.needs_pass:
        doc.authenticate("")
    zoom = dpi / 72
    matrix = pymupdf.Matrix(zoom, zoom)
    for page_no in range(start, end + 1):
        page = doc[page_no - 1]
        pix = page.get_pixmap(matrix=matrix)
        out = out_dir / f"page_{page_no:04d}.png"
        pix.save(str(out))
        print(f"page {page_no}: -> {out.name} ({pix.width}x{pix.height})")
    doc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
