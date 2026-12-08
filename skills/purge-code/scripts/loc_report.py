#!/usr/bin/env python3
"""Count lines of code (nonblank, not comment-only, not docstrings) per language.

Usage:
  loc_report.py <root>                          print report
  loc_report.py <root> --save baseline.json     print and save snapshot
  loc_report.py <root> --compare baseline.json  print delta against snapshot

In a git repository, files ignored by git are skipped. Standard library only.
"""
from __future__ import annotations

import argparse
import ast
import io
import json
import os
import subprocess
import sys
import tokenize
from pathlib import Path

LANGS = {
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
    ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
    ".vue": "Vue", ".py": "Python", ".go": "Go", ".rs": "Rust", ".java": "Java",
    ".kt": "Kotlin", ".cs": "C#", ".rb": "Ruby", ".php": "PHP", ".swift": "Swift",
    ".c": "C", ".h": "C", ".cpp": "C++", ".hpp": "C++", ".svelte": "Svelte",
}
HTML_COMMENTS = {"Vue", "Svelte"}
SKIP_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", ".next", ".nuxt",
    ".output", "coverage", "__pycache__", ".venv", "venv", ".tox",
    ".mypy_cache", ".ruff_cache", ".pytest_cache", "target", "migrations", "__generated__",
}
DO_NOT_EDIT = ("do not edit", "do not modify", "don't edit")
GENERATED_SUFFIXES = (".d.ts", ".min.js", ".pb.go", "_pb2.py", ".gen.go", ".gen.ts")
COMMENT_STARTS = ("//", "#", "/*", "*", "<!--", "--")
PY_NON_CODE = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
               tokenize.DEDENT, tokenize.ENCODING, tokenize.ENDMARKER}


def is_generated(path: Path, text: str) -> bool:
    if path.name.endswith(GENERATED_SUFFIXES):
        return True
    header = []
    for line in text.splitlines()[:40]:
        line = line.strip()
        if line and not line.startswith(COMMENT_STARTS):
            break
        header.append(line.lower())
    head = " ".join(header)
    return "@generated" in head or ("generated" in head and any(m in head for m in DO_NOT_EDIT))


def count_c_like(text: str, html: bool = False, raw_backticks: bool = False) -> int:
    """Lines holding code outside //, /* */ (and <!-- --> when html) comments."""
    code_lines: set[int] = set()
    line, i, n, state = 1, 0, len(text), None
    while i < n:
        c = text[i]
        if c == "\n":
            line += 1
            if state in ("//", "'", '"'):
                state = None
            i += 1
            continue
        if state is None:
            for opener in ("//", "/*", "<!--", '"""') if html else ("//", "/*", '"""'):
                if text.startswith(opener, i):
                    state = opener
                    if opener == '"""':
                        code_lines.add(line)
                    i += len(opener)
                    break
            else:
                if c in "'\"`":
                    state = c
                if not c.isspace():
                    code_lines.add(line)
                i += 1
            continue
        if state == "//":
            i += 1
        elif state in ("/*", "<!--"):
            closer = "*/" if state == "/*" else "-->"
            if text.startswith(closer, i):
                state = None
                i += len(closer)
            else:
                i += 1
        else:
            if not c.isspace():
                code_lines.add(line)
            if c == "\\" and not (state == "`" and raw_backticks):
                if i + 1 < n and text[i + 1] == "\n":
                    line += 1
                i += 2
            elif state == '"""' and text.startswith('"""', i):
                state = None
                i += 3
            else:
                if c == state:
                    state = None
                i += 1
    return len(code_lines)


def count_hash(text: str) -> int:
    return sum(1 for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#"))


def count_python(text: str) -> int:
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        tree = ast.parse(text)
    except (tokenize.TokenError, SyntaxError, ValueError):
        return count_hash(text)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) \
                    and isinstance(first.value.value, str):
                docstrings.add((first.lineno, first.col_offset))
    src = text.splitlines()
    code_lines = set()
    for tok in tokens:
        if tok.type in PY_NON_CODE or (tok.type == tokenize.STRING and tok.start in docstrings):
            continue
        for ln in range(tok.start[0], tok.end[0] + 1):
            if ln <= len(src) and src[ln - 1].strip():
                code_lines.add(ln)
    return len(code_lines)


def count_lines(text: str, lang: str) -> int:
    if lang == "Python":
        return count_python(text)
    if lang == "Ruby":
        return count_hash(text)
    return count_c_like(text, html=lang in HTML_COMMENTS, raw_backticks=lang == "Go")


def git_visible(root: Path) -> set[str] | None:
    """Paths (relative to root) git does not ignore, or None outside a git work tree."""
    try:
        res = subprocess.run(["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return {p for p in res.stdout.decode("utf-8", "replace").split("\0") if p}


def scan(root: Path) -> dict:
    result: dict[str, dict] = {}
    files: dict[str, int] = {}
    skipped = {"generated": 0, "ignored": 0}
    visible = git_visible(root)
    for dirpath, dirnames, filenames in os.walk(root):
        d = Path(dirpath)
        dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS and not x.startswith(".")
                       and not (d / x / "pyvenv.cfg").exists()]
        for name in filenames:
            path = d / name
            lang = LANGS.get(path.suffix)
            if not lang:
                continue
            rel = path.relative_to(root).as_posix()
            if visible is not None and rel not in visible:
                skipped["ignored"] += 1
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if is_generated(path, text):
                skipped["generated"] += 1
                continue
            n = count_lines(text, lang)
            files[rel] = n
            agg = result.setdefault(lang, {"files": 0, "loc": 0})
            agg["files"] += 1
            agg["loc"] += n
    return {"languages": result, "files": files, "skipped": skipped,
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
        before, after = base["files"], data["files"]
        for title, names, sizes in (("Files removed", sorted(set(before) - set(after)), before),
                                    ("Files added", sorted(set(after) - set(before)), after)):
            if names:
                print(f"\n{title} ({len(names)}):")
                for f in names:
                    print(f"  {f} ({sizes[f]} LOC)")
        changed = [(f, after[f] - before[f]) for f in after if f in before and after[f] != before[f]]
        for title, rows in (("Top reduced files", sorted((r for r in changed if r[1] < 0), key=lambda r: r[1])),
                            ("Top grown files", sorted((r for r in changed if r[1] > 0), key=lambda r: -r[1]))):
            if rows:
                print(f"\n{title}:")
                for f, delta in rows[:15]:
                    print(f"  {f}: {delta:+}")
    else:
        print(f"{'Language':<12}{'Files':>8}{'LOC':>10}")
        for lang in langs:
            v = data["languages"][lang]
            print(f"{lang:<12}{v['files']:>8}{v['loc']:>10}")
        print(f"{'TOTAL':<12}{len(data['files']):>8}{data['total']:>10}")
    skipped = data.get("skipped", {})
    if any(skipped.values()):
        print(f"\nSkipped: {skipped.get('generated', 0)} generated, {skipped.get('ignored', 0)} git-ignored")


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
    base = None
    if args.compare:
        try:
            base = json.loads(Path(args.compare).read_text())
            if not isinstance(base, dict) or not {"languages", "files", "total"} <= base.keys():
                raise ValueError("not a loc_report snapshot")
        except (OSError, ValueError) as e:
            print(f"error: cannot read baseline {args.compare}: {e}", file=sys.stderr)
            return 1
    data = scan(root)
    print_report(data, base)
    if args.save:
        out = Path(args.save)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, indent=1))
        print(f"\nSaved snapshot to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
