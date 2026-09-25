#!/usr/bin/env python3
"""Read-only, reproducible code and optional documentation line counts."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


DEFAULT_ROOTS = ("src", "scripts", "config")
DEFAULT_EXTS = (".ts", ".mts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".css", ".html", ".sh", ".py")
DOC_EXTS = {".md", ".html"}
EXCLUDED_DIRS = {
    ".git", ".worktrees", "node_modules", "vendor", "dist", "build", "coverage",
    ".next", ".nuxt", ".cache", ".venv", "venv", "__pycache__", "playwright-report",
    "test-results", "tmp", "temp", "logs",
}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e"}


def empty_bucket() -> dict[str, int]:
    return {key: 0 for key in ("files", "physical", "blank", "nonblank", "comment", "net_code")}


def add(bucket: dict[str, int], counts: dict[str, int]) -> None:
    bucket["files"] += 1
    for key in counts:
        bucket[key] += counts[key]


def tracked_and_untracked(root: Path) -> list[Path] | None:
    try:
        top = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        if Path(top).resolve() != root:
            return None
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            check=True, capture_output=True,
        )
        return sorted({Path(os.fsdecode(item)) for item in result.stdout.split(b"\0") if item})
    except (OSError, subprocess.CalledProcessError):
        return None


def candidate_paths(root: Path, roots: tuple[str, ...]) -> list[Path]:
    git_paths = tracked_and_untracked(root)
    if git_paths is not None:
        return git_paths
    paths = [path.relative_to(root) for path in root.iterdir() if path.is_file()]
    for source in (*roots, "docs"):
        folder = root / source
        if not folder.is_dir():
            continue
        for current, dirs, files in os.walk(folder, followlinks=False):
            dirs[:] = [name for name in dirs if name not in EXCLUDED_DIRS]
            paths.extend((Path(current) / name).relative_to(root) for name in files)
    return sorted(set(paths))


def selected_files(root: Path, roots: tuple[str, ...], extensions: tuple[str, ...], docs: bool) -> tuple[list[Path], list[Path]]:
    code_files: list[Path] = []
    doc_files: list[Path] = []
    for relative in candidate_paths(root, roots):
        if relative.is_absolute() or ".." in relative.parts or any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        full = root / relative
        if not full.is_file() or full.is_symlink():
            continue
        suffix = relative.suffix.lower()
        if docs and relative.parts[0] == "docs" and suffix in DOC_EXTS:
            doc_files.append(relative)
        elif suffix in extensions and (len(relative.parts) == 1 or relative.parts[0] in roots):
            code_files.append(relative)
    return code_files, doc_files


def is_test(relative: Path) -> bool:
    if any(part.lower() in TEST_DIRS for part in relative.parts[:-1]):
        return True
    name = relative.name.lower()
    return name.startswith("test_") or relative.stem.endswith(("_test", ".test", ".spec"))


def physical_lines(data: bytes) -> int:
    return data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)


def count_text(data: bytes, extension: str, code: bool) -> dict[str, int]:
    lines = data.decode("utf-8-sig").splitlines()
    counts = {key: 0 for key in ("physical", "blank", "nonblank", "comment", "net_code")}
    block = False
    html_block = False
    template = False
    for line in lines:
        counts["physical"] += 1
        if not line.strip():
            counts["blank"] += 1
            continue
        counts["nonblank"] += 1
        if not code:
            continue
        has_code = template
        quote: str | None = "`" if template else None
        escaped = False
        index = 0
        while index < len(line):
            if html_block:
                end = line.find("-->", index)
                if end < 0:
                    break
                html_block, index = False, end + 3
                continue
            if block:
                end = line.find("*/", index)
                if end < 0:
                    break
                block, index = False, end + 2
                continue
            char = line[index]
            next_char = line[index + 1] if index + 1 < len(line) else ""
            if quote:
                has_code = True
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == quote:
                    quote = None
                    if char == "`":
                        template = False
                index += 1
                continue
            if extension == ".html" and line.startswith("<!--", index):
                html_block, index = True, index + 4
                continue
            if char == "/" and next_char == "*" and extension not in {".py", ".sh"}:
                block, index = True, index + 2
                continue
            if char == "/" and next_char == "/" and extension not in {".css", ".html", ".py", ".sh"}:
                break
            if char == "#" and extension in {".py", ".sh"}:
                break
            if char in {"\"", "'", "`"}:
                quote = char
                has_code = True
                if char == "`":
                    template = True
                index += 1
                continue
            if not char.isspace():
                has_code = True
            index += 1
        counts["net_code" if has_code else "comment"] += 1
    if counts["physical"] != physical_lines(data):
        raise ValueError("line ending mismatch: unsupported newline convention")
    if counts["physical"] != counts["blank"] + counts["nonblank"]:
        raise AssertionError("physical line accounting failed")
    if code and counts["nonblank"] != counts["comment"] + counts["net_code"]:
        raise AssertionError("code line accounting failed")
    return counts


def summarize(root: Path, roots: tuple[str, ...], extensions: tuple[str, ...], docs: bool) -> dict:
    root = root.resolve()
    code_files, doc_files = selected_files(root, roots, extensions, docs)
    groups = {"production_and_tooling": empty_bucket(), "tests": empty_bucket(), "docs": empty_bucket()}
    by_extension: dict[str, dict[str, int]] = {}
    for relative in code_files:
        extension = relative.suffix.lower()
        data = (root / relative).read_bytes()
        counts = count_text(data, extension, True)
        add(groups["tests" if is_test(relative) else "production_and_tooling"], counts)
        add(by_extension.setdefault(extension, empty_bucket()), counts)
    for relative in doc_files:
        add(groups["docs"], count_text((root / relative).read_bytes(), relative.suffix.lower(), False))
    total = empty_bucket()
    for bucket in groups.values():
        for key, value in bucket.items():
            total[key] += value
    test_code = groups["tests"]["net_code"]
    return {
        "schema_version": 1,
        "project": str(root),
        "scope": {"code_roots": list(roots), "code_extensions": list(extensions), "docs": docs, "doc_extensions": sorted(DOC_EXTS) if docs else []},
        "groups": groups,
        "total": total,
        "code_by_extension": by_extension,
        "test_share_of_net_code_percent": round(test_code / total["net_code"] * 100, 1) if total["net_code"] else 0,
    }


def compare(current: dict, baseline: dict) -> dict:
    if current["schema_version"] != baseline.get("schema_version") or current["project"] != baseline.get("project") or current["scope"] != baseline.get("scope"):
        raise ValueError("baseline project or counting scope differs from current run")
    return {
        group: {key: current["groups"][group][key] - baseline["groups"][group][key] for key in ("files", "physical", "nonblank", "net_code")}
        for group in current["groups"]
    } | {"total": {key: current["total"][key] - baseline["total"][key] for key in ("files", "physical", "nonblank", "net_code")}}


def markdown(report: dict) -> str:
    groups = report["groups"]
    rows = [("业务代码及工具", groups["production_and_tooling"]), ("测试代码", groups["tests"])]
    if report["scope"]["docs"]:
        rows.append(("docs/ 文本文档", groups["docs"]))
    rows.append(("合计", report["total"]))
    lines = ["| 类别 | 文件数 | 物理行 | 非空行 | 净代码行 |", "|---|---:|---:|---:|---:|"]
    for label, bucket in rows:
        net = "—" if label.startswith("docs/") else f'{bucket["net_code"]:,}'
        lines.append(f'| {label} | {bucket["files"]:,} | {bucket["physical"]:,} | {bucket["nonblank"]:,} | {net} |')
    lines.append(f'\n测试代码占净代码：{report["test_share_of_net_code_percent"]:.1f}%')
    if "delta" in report:
        delta = report["delta"]["total"]
        lines.append(f'同口径变化：文件 {delta["files"]:+,}，物理行 {delta["physical"]:+,}，非空行 {delta["nonblank"]:+,}，净代码行 {delta["net_code"]:+,}。')
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="project root (current working tree)")
    parser.add_argument("--docs", action="store_true", help="include docs/ Markdown and HTML")
    parser.add_argument("--code-root", action="append", help="source directory; repeat to replace default roots")
    parser.add_argument("--code-ext", action="append", help="code extension; repeat to replace default extensions")
    parser.add_argument("--baseline", type=Path, help="previous JSON output for like-for-like comparison")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args()
    root = args.project.expanduser().resolve()
    if not root.is_dir():
        parser.error(f"project directory does not exist: {root}")
    roots = tuple(sorted(set(args.code_root or DEFAULT_ROOTS)))
    if any(not name or name in {".", ".."} or Path(name).is_absolute() or ".." in Path(name).parts for name in roots):
        parser.error("--code-root must be a relative directory inside the project")
    extensions = tuple(sorted({ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in (args.code_ext or DEFAULT_EXTS)}))
    try:
        report = summarize(root, roots, extensions, args.docs)
        if args.baseline:
            report["delta"] = compare(report, json.loads(args.baseline.read_text(encoding="utf-8")))
    except (OSError, UnicodeError, ValueError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json else markdown(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
