#!/usr/bin/env python3
"""导出 PDF 指定页的文本层（用于读取印刷目录）。

用法:
    python scripts/pdf/dump_pdf_text.py <pdf> <起始页> <结束页>
页码为 1 起始（含两端）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pypdf


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    reader = pypdf.PdfReader(sys.argv[1])
    if reader.is_encrypted:
        reader.decrypt("")
    start, end = int(sys.argv[2]), int(sys.argv[3])
    for page_no in range(start, end + 1):
        text = (reader.pages[page_no - 1].extract_text() or "").strip()
        print(f"\n===== PDF 第 {page_no} 页 =====")
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
