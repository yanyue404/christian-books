#!/usr/bin/env python3
"""
推送到 Git 远端：先上传 Git LFS 对象（带进度），再 git push。

用法（在仓库根目录）:
    python scripts/push_remote.py
    python scripts/push_remote.py --dry-run
    python scripts/push_remote.py --remote origin --branch main --concurrent 16
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

PENDING_LINE = re.compile(r"^\t(.+) \(([0-9a-f]{40})\)\s*$")
UPLOAD_PROGRESS = re.compile(
    r"(?i)(uploading|upload).*?(\d+)\s*/\s*(\d+)|(\d+)\s*%\s*\((\d+)/(\d+)\)"
)


@dataclass(frozen=True)
class LfsObject:
    path: str
    oid: str
    size: int | None


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def human_size(num: int) -> str:
    units = ("B", "KB", "MB", "GB")
    value = float(num)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{num} B"


def run_git(
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    if check and result.returncode != 0:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise SystemExit(result.returncode)
    return result


def current_branch(cwd: Path) -> str:
    result = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd)
    return result.stdout.strip()


def commits_ahead(cwd: Path, remote: str, branch: str) -> int:
    remote_ref = f"{remote}/{branch}"
    result = run_git(
        ["rev-list", "--count", f"{remote_ref}..{branch}"],
        cwd=cwd,
        check=False,
    )
    if result.returncode != 0:
        return 0
    return int(result.stdout.strip() or "0")


def parse_lfs_pending(status_text: str, root: Path) -> list[LfsObject]:
    objects: list[LfsObject] = []
    in_push_section = False
    for line in status_text.splitlines():
        if line.startswith("Objects to be pushed"):
            in_push_section = True
            continue
        if in_push_section:
            if line.startswith("\t"):
                match = PENDING_LINE.match(line)
                if match:
                    rel = match.group(1)
                    oid = match.group(2)
                    full = root / rel
                    size = full.stat().st_size if full.is_file() else None
                    objects.append(LfsObject(path=rel, oid=oid, size=size))
                continue
            if line.strip() == "":
                continue
            break
    return objects


def list_pending_lfs(cwd: Path, remote: str, branch: str) -> list[LfsObject]:
    run_git(["fetch", remote, branch], cwd=cwd, check=False)
    result = run_git(["lfs", "status"], cwd=cwd)
    return parse_lfs_pending(result.stdout, cwd)


def print_pending_summary(objects: list[LfsObject]) -> int:
    if not objects:
        print("没有待上传的 Git LFS 对象。")
        return 0
    total = sum(o.size or 0 for o in objects)
    print(f"待上传 LFS：{len(objects)} 个文件，合计约 {human_size(total)}")
    print()
    for index, obj in enumerate(objects, start=1):
        size_txt = human_size(obj.size) if obj.size is not None else "未知大小"
        print(f"  {index:>2}. {size_txt:>10}  {obj.path}")
    print()
    return total


def stream_command(
    argv: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    label: str,
) -> int:
    print(f"── {label} ──")
    process = subprocess.Popen(
        argv,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    assert process.stdout is not None
    for line in process.stdout:
        line = line.rstrip("\r\n")
        if not line:
            continue
        if UPLOAD_PROGRESS.search(line) or "LFS" in line or "MiB" in line or "MB/s" in line:
            print(f"  ▶ {line}")
        else:
            print(f"    {line}")
    return process.wait()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="推送远端：Git LFS（显示进度）+ git push。",
    )
    parser.add_argument("--remote", default="origin", help="远端名（默认: origin）")
    parser.add_argument("--branch", default=None, help="分支名（默认: 当前分支）")
    parser.add_argument(
        "--concurrent",
        type=int,
        default=16,
        help="LFS 并发上传数（默认: 16）",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只列出待上传 LFS，不实际推送",
    )
    parser.add_argument(
        "--skip-lfs",
        action="store_true",
        help="跳过 LFS，仅 git push（不推荐）",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = repo_root()
    if not (root / ".git").is_dir():
        print("错误：请在 git 仓库根目录运行。", file=sys.stderr)
        return 1

    branch = args.branch or current_branch(root)
    remote = args.remote
    refspec = f"{branch}:{branch}"

    ahead = commits_ahead(root, remote, branch)
    if ahead:
        print(f"本地 {branch} 比 {remote}/{branch} 超前 {ahead} 个提交。")
    else:
        print(f"本地 {branch} 与 {remote}/{branch} 提交已同步（仍可能缺 LFS 对象）。")
    print()

    pending = list_pending_lfs(root, remote, branch)
    print_pending_summary(pending)

    if args.dry_run:
        return 0

    if not pending and ahead == 0:
        print("无需推送。")
        return 0

    env = os.environ.copy()
    env["GIT_LFS_FORCE_PROGRESS"] = "1"
    env["GIT_LFS_PROGRESS"] = "1"
    env["GIT_LFS_LOG_STATS"] = "1"

    git_env = env.copy()

    if pending and not args.skip_lfs:
        lfs_argv = [
            "git",
            f"-c=lfs.concurrenttransfers={args.concurrent}",
            "lfs",
            "push",
            remote,
            branch,
        ]
        code = stream_command(lfs_argv, cwd=root, env=git_env, label="上传 Git LFS")
        if code != 0:
            print(f"LFS 上传失败，退出码 {code}", file=sys.stderr)
            return code
        print()

    if ahead == 0:
        print("提交已在远端，LFS 上传完成。")
        return 0

    push_argv = ["git", "push", "--progress", remote, refspec]
    code = stream_command(push_argv, cwd=root, env=git_env, label="git push")
    if code != 0:
        print(f"git push 失败，退出码 {code}", file=sys.stderr)
        return code

    print()
    print("推送完成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())