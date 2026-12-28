#!/usr/bin/env python3
"""检查 PDF 书签与文本层，为重做目录做准备（只读，不修改原文件）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pypdf

if len(sys.argv) < 2:
    print("用法: python scripts/pdf/inspect_pdf_toc.py <pdf>")
    raise SystemExit(1)
PDF = Path(sys.argv[1])

reader = pypdf.PdfReader(str(PDF))
print(f"pages: {len(reader.pages)}")

print("\n== 现有书签（前 25 条）==")
count = 0


def walk(outlines, depth=0):
    global count
    for item in outlines:
        if isinstance(item, list):
            walk(item, depth + 1)
        else:
            if count >= 25:
                return
            count += 1
            try:
                page = reader.get_destination_page_number(item)
            except Exception:
                page = "?"
            print("  " * depth + repr(item.title)[:70], "->", page)


try:
    walk(reader.outline)
except Exception as exc:
    print("读取书签失败:", exc)

print("\n== 前 12 页文本抽样 ==")
for i in range(min(12, len(reader.pages))):
    text = (reader.pages[i].extract_text() or "").strip().replace("\n", " ")
    print(f"--- pdf page {i + 1}: {text[:100]!r}")
