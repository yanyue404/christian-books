#!/usr/bin/env python3
"""按 JSON 目录重建扫描版 PDF 的书签（替换原有书签）。

用法:
    python scripts/pdf/rebuild_pdf_toc.py <输入.pdf> <目录.json> <输出.pdf>

目录 JSON 格式:
{
  "offset": 3,                 // PDF 页码 = 书页页码 + offset（1 起始）
  "toc": [
    {"title": "前言", "page": 21},
    {"title": "第一部 ...", "page": 23, "children": [{"title": "第一章 ...", "page": 24}]}
  ]
}
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pypdf


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    pdf_path = Path(sys.argv[1])
    toc_path = Path(sys.argv[2])
    out_path = Path(sys.argv[3])

    spec = json.loads(toc_path.read_text(encoding="utf-8"))
    offset = int(spec.get("offset", 0))
    toc = spec["toc"]

    reader = pypdf.PdfReader(str(pdf_path))
    if reader.is_encrypted:
        reader.decrypt("")
    total = len(reader.pages)

    writer = pypdf.PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    if reader.metadata:
        writer.add_metadata(
            {k: v for k, v in reader.metadata.items() if isinstance(v, str)}
        )

    def add_items(items: list[dict], parent=None) -> None:
        for item in items:
            page_index = int(item["page"]) + offset - 1  # 转 0 起始
            if not 0 <= page_index < total:
                raise ValueError(f"页码越界: {item['title']} -> PDF 页 {page_index + 1}")
            ref = writer.add_outline_item(item["title"], page_index, parent=parent)
            children = item.get("children")
            if children:
                add_items(children, parent=ref)

    add_items(toc)
    writer.page_mode = "/UseOutlines"  # 打开时显示书签栏

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "wb") as fh:
        writer.write(fh)

    count = sum(1 + len(i.get("children", [])) for i in toc)
    print(f"已写入 {count} 条书签 -> {out_path}（共 {total} 页）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
