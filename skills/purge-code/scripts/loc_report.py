#!/usr/bin/env python3
"""Count logical lines of code (no blanks, no comment-only lines) per language.

Usage:
  loc_report.py <root>                          print report
  loc_report.py <root> --save baseline.json     print and save snapshot
  loc_report.py <root> --compare baseline.json  print delta against snapshot

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

LANGS = {
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".vue": "Vue", ".py": "Python", ".go": "Go", ".rs": "Rust", ".java": "Java",
    ".kt": "Kotlin", ".cs": "C#", ".rb": "Ruby", ".php": "PHP", ".swift": "Swift",
    ".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++", ".svelte": "Svelte",
}
HASH_COMMENT = {"Python", "Ruby"}
SKIP_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", "out", ".next", ".nuxt",
    ".output", "coverage", "__pycache__", ".venv", "venv", "env", ".tox",
    ".mypy_cache", ".ruff_cache", ".pytest_cache", "target", ".purge-code",
    "migrations", "generated", "__generated__",
}
GENERATED_MARKERS = ("code generated", "do not edit", "@generated", "auto-generated")
GENERATED_SUFFIXES = (".d.ts", ".min.js", ".pb.go", "_pb2.py", ".gen.go", ".gen.ts")


def is_generated(path: Path, head: str) -> bool:
    if path.name.endswith(GENERATED_SUFFIXES):
        return True
    low = head.lower()
    return any(m in low for m in GENERATED_MARKERS)


def count_lines(text: str, lang: str) -> int:
    count, in_block = 0, False
    block_open, block_close = ("/*", "*/")
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if lang in HASH_COMMENT:
            if line.startswith("#"):
                continue
        else:
            if in_block:
                if block_close in line:
                    in_block = False
                    rest = line.split(block_close, 1)[1].strip()
                    if rest and not rest.startswith("//"):
                        count += 1
                continue
            if line.startswith("//") or line.startswith("<!--") and line.endswith("-->"):
                continue
            if line.startswith(block_open):
                if block_close not in line[2:]:
                    in_block = True
                    continue
                rest = line.split(block_close, 1)[1].strip()
                if not rest or rest.startswith("//"):
                    continue
        count += 1
    return count


def python_docstring_lines(text: str) -> int:
    """Lines inside standalone triple-quoted strings (docstrings) to subtract."""
    total = 0
    for m in re.finditer(r'^[ \t]*[rRbBuU]?("""|\'\'\')(.*?)\1', text, re.S | re.M):
        total += sum(1 for ln in m.group(0).splitlines() if ln.strip())
    return total


def scan(root: Path) -> dict:
    result: dict[str, dict] = {}
    files: dict[str, int] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            path = Path(dirpath) / name
            lang = LANGS.get(path.suffix)
            if not lang:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if is_generated(path, text[:600]):
                continue
            n = count_lines(text, lang)
            if lang == "Python":
                n = max(0, n - python_docstring_lines(text))
            rel = str(path.relative_to(root))
            files[rel] = n
            agg = result.setdefault(lang, {"files": 0, "loc": 0})
            agg["files"] += 1
            agg["loc"] += n
    return {"languages": result, "files": files,
            "total": sum(v["loc"] for v in result.values())}


def print_report(data: dict, base: dict | None) -> None:
    langs = sorted(set(data["languages"]) | set((base or {}).get("languages", {})))
    if base:
        print(f"{'Language':<12}{'Before':>10}{'After':>10}{'Delta':>10}{'%':>8}")
        for lang in langs:
            b = base["languages"].get(lang, {}).get("loc", 0)
            a = data["languages"].get(lang, {}).get("loc", 0)
            pct = f"{(a - b) / b * 100:.1f}" if b else "-"
            print(f"{lang:<12}{b:>10}{a:>10}{a - b:>+10}{pct:>8}")
        b, a = base["total"], data["total"]
        pct = f"{(a - b) / b * 100:.1f}" if b else "-"
        print(f"{'TOTAL':<12}{b:>10}{a:>10}{a - b:>+10}{pct:>8}")
        removed = sorted(set(base["files"]) - set(data["files"]))
        if removed:
            print(f"\nFiles removed ({len(removed)}):")
            for f in removed:
                print(f"  - {f} ({base['files'][f]} LOC)")
        shrunk = sorted(
            ((f, base["files"][f] - n) for f, n in data["files"].items()
             if f in base["files"] and base["files"][f] > n),
            key=lambda x: -x[1])[:15]
        if shrunk:
            print("\nTop reduced files:")
            for f, d in shrunk:
                print(f"  {f}: -{d}")
    else:
        print(f"{'Language':<12}{'Files':>8}{'LOC':>10}")
        for lang in langs:
            v = data["languages"][lang]
            print(f"{lang:<12}{v['files']:>8}{v['loc']:>10}")
        print(f"{'TOTAL':<12}{len(data['files']):>8}{data['total']:>10}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", nargs="?", default=".")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--save", metavar="FILE")
    g.add_argument("--compare", metavar="FILE")
    args = p.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 1
    data = scan(root)
    base = json.loads(Path(args.compare).read_text()) if args.compare else None
    print_report(data, base)
    if args.save:
        out = Path(args.save)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=1))
        print(f"\nSaved snapshot to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
