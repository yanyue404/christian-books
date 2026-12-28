#!/usr/bin/env python3
"""从扫描版 PDF 导出指定页的内嵌图片（JP2 自动转 PNG；JBIG2 页跳过并报告）。

用法:
    python scripts/pdf/extract_pdf_pages.py <pdf> <起始页> <结束页> <输出目录>
页码为 1 起始（含两端）。
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import pypdf


def main() -> int:
    if len(sys.argv) < 5:
        print(__doc__)
        return 1
    pdf_path = Path(sys.argv[1])
    start, end = int(sys.argv[2]), int(sys.argv[3])
    out_dir = Path(sys.argv[4])
    out_dir.mkdir(parents=True, exist_ok=True)

    reader = pypdf.PdfReader(str(pdf_path))
    if reader.is_encrypted:
        reader.decrypt("")

    jbig2_pages: list[int] = []
    empty_pages: list[int] = []
    for page_no in range(start, end + 1):
        page = reader.pages[page_no - 1]
        try:
            images = list(page.images)
        except Exception as exc:
            if "jbig2" in str(exc).lower():
                jbig2_pages.append(page_no)
            else:
                print(f"page {page_no}: 读取失败 {exc}")
            continue
        if not images:
            empty_pages.append(page_no)
            continue
        image = max(images, key=lambda im: len(im.data))
        suffix = Path(image.name).suffix.lower()
        if suffix in {".jp2", ".j2k", ".jpx"}:
            from PIL import Image

            img = Image.open(io.BytesIO(image.data))
            out = out_dir / f"page_{page_no:04d}.png"
            img.save(out)
        else:
            out = out_dir / f"page_{page_no:04d}{suffix or '.jpg'}"
            out.write_bytes(image.data)
        print(f"page {page_no}: -> {out.name}")

    if jbig2_pages:
        print(f"\nJBIG2 编码页（pypdf 无法解码）: {jbig2_pages}")
    if empty_pages:
        print(f"无图片页: {empty_pages}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
