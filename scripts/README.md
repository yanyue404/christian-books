# 脚本说明

按用途分三组，均需 Python 3.10+，在**仓库根目录**执行。

| 组 | 脚本 | 作用 |
|----|------|------|
| 书单 `books/` | [list_books.py](books/list_books.py) | 扫描仓库，列出已收录电子书 |
| | [gen_book_guide.py](books/gen_book_guide.py) | 查公开互联网资料，生成简介与目录 |
| PDF `pdf/` | [inspect_pdf_toc.py](pdf/inspect_pdf_toc.py) | 查看 PDF 现有书签与文本层 |
| | [render_pdf_pages.py](pdf/render_pdf_pages.py) | 把指定页渲染为 PNG（加密 / JBIG2 扫描页可用） |
| | [extract_pdf_pages.py](pdf/extract_pdf_pages.py) | 导出指定页的内嵌图片（JP2 自动转 PNG） |
| | [rebuild_pdf_toc.py](pdf/rebuild_pdf_toc.py) | 按 JSON 目录重建 PDF 书签 |
| 推送 | [push_remote.py](push_remote.py) | 推送远端：LFS 带进度 + `git push` |

`books/` 与 `push_remote.py` 只用标准库；`pdf/` 的第三方依赖统一声明在仓库根目录 [requirements.txt](../requirements.txt)：

```powershell
# 可选：先建虚拟环境
python -m venv .venv; .venv\Scripts\Activate.ps1

# 安装依赖（去掉镜像参数即走官方 PyPI）
pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

## books/list_books.py

扫描仓库根目录，输出符合命名规范（`《书名》- 作者.pdf` / `.epub`）的书单。

```powershell
# 纯文本（默认）
python scripts/books/list_books.py

# Markdown 表格，可粘贴到仓库 README
python scripts/books/list_books.py --format markdown

# JSON，给其他工具读（亦可写入仓库根目录 books.json）
python scripts/books/list_books.py --format json > books.json

# 指定扫描目录
python scripts/books/list_books.py --root D:\books
```

`--format` 可选：`text`、`markdown`、`json`。

## books/gen_book_guide.py

先拉取公开资料，再交给 AI 整理成 `guides/*.md` 那种简介、目录、依据。来源不限维基，按可用性取用：

- 网页检索（DuckDuckGo），并抓取出版社 / CCEL / Archive 等书页正文
- [Internet Archive](https://archive.org)
- [Google Books](https://developers.google.com/books)
- [Open Library](https://openlibrary.org)
- 维基百科（书 / 作者条目）

AI 只转述已拉取的来源，不会编造章题。未设置 API Key，或加了 `--no-ai` 时，输出资料草稿。

```powershell
# 单本，打印到终端
python scripts/books/gen_book_guide.py --title 天路历程 --author 约翰·班扬

# 指定英文原名（提高维基命中率），写入 guides/
python scripts/books/gen_book_guide.py --title 魔鬼家书 --author "C.S.路易斯" --en-title "The Screwtape Letters" --write

# 扫描仓库电子书（自动跳过注释类）
python scripts/books/gen_book_guide.py --from-repo --write

# 只拉资料，不调用模型
python scripts/books/gen_book_guide.py --title 渴慕神 --author 陶恕 --no-ai

# 覆盖已有导读
python scripts/books/gen_book_guide.py --title 天路历程 --author 约翰·班扬 --write --force
```

`--write` 默认不覆盖已有文件，需要覆盖时加 `--force`。

| 参数 | 说明 |
|------|------|
| `--title` / `--author` | 中文书名（不要带书名号）和作者 |
| `--en-title` | 英文原名 |
| `--from-repo` | 扫描仓库中符合命名规范的书 |
| `--no-ai` | 只拉资料，不调用模型 |
| `--write` | 写入 `guides/<书名>.md` |
| `--force` | 覆盖已有导读 |

单本模式必须同时给 `--title` 和 `--author`，或改用 `--from-repo`。

## pdf/ —— 扫描书目录修复流程

扫描版 PDF 常没有书签，或书签是垃圾（如扫描图片路径）。修复流程：

```powershell
# 1. 看现有书签和文本层（判断是不是扫描件）
python scripts/pdf/inspect_pdf_toc.py <书.pdf>

# 2. 渲染书内印刷目录页（通常在 PDF 前 20 页），人工/AI 读出章节与书页页码
python scripts/pdf/render_pdf_pages.py <书.pdf> 10 16 temp/toc 150

# 3. 把章节整理成 JSON，存 data/toc/<书名>.json（入库保留，格式见下）
#    并确定 offset：PDF 页码 = 书页页码 + offset（渲染某一章首页即可核对）

# 4. 重建书签，输出新文件
python scripts/pdf/rebuild_pdf_toc.py <书.pdf> data/toc/<书名>.json <输出.pdf>
```

目录 JSON 格式（`offset` 为 PDF 页码与书页页码之差，1 起始）：

```json
{
  "offset": 3,
  "toc": [
    { "title": "前言", "page": 21 },
    { "title": "第一部 ...", "page": 23, "children": [ { "title": "第一章 ...", "page": 24 } ] }
  ]
}
```

现成例子：[../data/toc/上帝恩典的留声机.json](../data/toc/上帝恩典的留声机.json)。

`extract_pdf_pages.py` 是备选：不渲染整页，只抽内嵌扫描图（JBIG2 编码页抽不了，此时用 `render_pdf_pages.py`）。

## push_remote.py

大文件走 Git LFS 时，普通 `git push` 在终端里常常长时间无输出。本脚本会：

1. 列出待上传的 LFS 文件与合计大小
2. 启用 `GIT_LFS_FORCE_PROGRESS`，实时打印 LFS 上传进度
3. 再执行 `git push --progress`

```powershell
# 推送到 origin / 当前分支（默认）
python scripts/push_remote.py

# 只看将要上传哪些 LFS，不推送
python scripts/push_remote.py --dry-run

# 指定分支与并发上传数
python scripts/push_remote.py --remote origin --branch main --concurrent 32
```

| 参数 | 说明 |
|------|------|
| `--remote` | 远端名，默认 `origin` |
| `--branch` | 分支名，默认当前分支 |
| `--concurrent` | LFS 并发上传，默认 `16` |
| `--dry-run` | 只预览待传 LFS |
| `--skip-lfs` | 跳过 LFS（仅 `git push`，一般不推荐） |

需已配置好 Git 凭据（与平时 `git push` 相同）。

## 环境变量

`gen_book_guide.py` 调用 AI 时需要 `OPENAI_API_KEY`；另外两个可选。其余脚本不需要。

| 变量 | 必填 | 说明 |
|------|------|------|
| `OPENAI_API_KEY` | 调用 AI 时必填 | 接口密钥 |
| `OPENAI_BASE_URL` | 否 | 默认 `https://api.openai.com/v1`，可换成 DeepSeek 等兼容接口 |
| `OPENAI_MODEL` | 否 | 默认 `gpt-4o-mini` |

不要把密钥写进仓库或脚本。

### Windows PowerShell（当前窗口，关掉即失效）

```powershell
$env:OPENAI_API_KEY = "sk-你的密钥"
$env:OPENAI_BASE_URL = "https://api.openai.com/v1"
$env:OPENAI_MODEL = "gpt-4o-mini"
```

DeepSeek 等兼容接口：

```powershell
$env:OPENAI_API_KEY = "sk-你的密钥"
$env:OPENAI_BASE_URL = "https://api.deepseek.com/v1"
$env:OPENAI_MODEL = "deepseek-chat"
```

设完后在**同一个窗口**运行脚本。

### Windows 长期保存（新开终端也有效）

```powershell
[System.Environment]::SetEnvironmentVariable("OPENAI_API_KEY", "sk-你的密钥", "User")
[System.Environment]::SetEnvironmentVariable("OPENAI_BASE_URL", "https://api.openai.com/v1", "User")
[System.Environment]::SetEnvironmentVariable("OPENAI_MODEL", "gpt-4o-mini", "User")
```

写入用户环境后须**新开一个终端**才会生效。

### 查看是否已设置

```powershell
echo $env:OPENAI_API_KEY
echo $env:OPENAI_BASE_URL
echo $env:OPENAI_MODEL
```

未设置 `OPENAI_API_KEY` 时，脚本会自动走维基草稿，不报错退出。
