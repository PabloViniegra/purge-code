#!/usr/bin/env python3
"""Detect the verification commands (test, lint, typecheck, build) of a project.

Usage: detect_checks.py <root>

Prints JSON: [{"dir": ..., "kind": ..., "cmd": ...}, ...]
Detection only — it never runs anything. Review the list before using it.
Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv", "__pycache__"}
NPM_KINDS = {
    "test": "test", "test:unit": "test", "lint": "lint",
    "typecheck": "typecheck", "type-check": "typecheck", "check-types": "typecheck",
    "tsc": "typecheck", "check": "typecheck", "build": "build",
}


def pkg_manager(d: Path) -> str:
    for lock, pm in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"),
                     ("bun.lockb", "bun"), ("bun.lock", "bun")):
        if (d / lock).exists():
            return pm
    return "npm"


def node_checks(d: Path) -> list[tuple[str, str]]:
    try:
        pkg = json.loads((d / "package.json").read_text())
    except (OSError, ValueError):
        return []
    scripts = pkg.get("scripts", {})
    pm = pkg_manager(d)
    out = [(kind, f"{pm} run {name}") for name, kind in NPM_KINDS.items() if name in scripts]
    kinds = {k for k, _ in out}
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    runner = "npx" if pm == "npm" else f"{pm} exec"
    if "test" not in kinds and "@angular/core" in deps and (d / "angular.json").exists():
        out.append(("test", f"{runner} ng test --watch=false"))
    if "typecheck" not in kinds:
        if "svelte-check" in deps:
            out.append(("typecheck", f"{runner} svelte-check"))
        elif "@angular/core" in deps and "build" not in kinds:
            out.append(("typecheck", f"{runner} ng build"))
        elif "vue-tsc" in deps:
            out.append(("typecheck", f"{runner} vue-tsc --noEmit"))
        elif "typescript" in deps and (d / "tsconfig.json").exists():
            out.append(("typecheck", f"{runner} tsc --noEmit"))
    return out


def python_checks(d: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    text = ""
    for f in ("pyproject.toml", "setup.cfg", "tox.ini", "pytest.ini", "requirements-dev.txt", "requirements.txt"):
        if (d / f).exists():
            text += (d / f).read_text(errors="ignore").lower()
    pyproject = {}
    if tomllib and (d / "pyproject.toml").exists():
        try:
            pyproject = tomllib.loads((d / "pyproject.toml").read_text())
        except (ValueError, OSError):
            pass
    tools = pyproject.get("tool", {})
    prefix = "uv run " if (d / "uv.lock").exists() else "poetry run " if (d / "poetry.lock").exists() else ""
    if "pytest" in text or "pytest" in tools or (d / "tests").is_dir() or (d / "conftest.py").exists():
        out.append(("test", f"{prefix}pytest -q"))
    if "ruff" in text or "ruff" in tools or (d / "ruff.toml").exists():
        out.append(("lint", f"{prefix}ruff check ."))
    elif "flake8" in text or (d / ".flake8").exists():
        out.append(("lint", f"{prefix}flake8"))
    if "mypy" in text or "mypy" in tools or (d / "mypy.ini").exists():
        out.append(("typecheck", f"{prefix}mypy ."))
    elif "pyright" in text or (d / "pyrightconfig.json").exists():
        out.append(("typecheck", f"{prefix}pyright"))
    return out


def go_checks(d: Path) -> list[tuple[str, str]]:
    out = [("build", "go build ./..."), ("typecheck", "go vet ./..."), ("test", "go test ./...")]
    if any((d / f).exists() for f in (".golangci.yml", ".golangci.yaml", ".golangci.toml")):
        out.append(("lint", "golangci-lint run"))
    elif (d / "staticcheck.conf").exists():
        out.append(("lint", "staticcheck ./..."))
    return out


def rust_checks(d: Path) -> list[tuple[str, str]]:
    return [
        ("build", "cargo check --all-targets --all-features"),
        ("lint", "cargo clippy --all-targets --all-features -- -D warnings"),
        ("test", "cargo test --all-features"),
    ]


def make_checks(d: Path) -> list[tuple[str, str]]:
    text = (d / "Makefile").read_text(errors="ignore")
    targets = set(re.findall(r"^([a-zA-Z][\w-]*):", text, re.M))
    return [(k, f"make {t}") for t, k in
            (("test", "test"), ("lint", "lint"), ("typecheck", "typecheck"), ("check", "typecheck"))
            if t in targets]


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 1
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS and not x.startswith(".")]
        d, names = Path(dirpath), set(filenames)
        checks = []
        if "package.json" in names:
            checks += node_checks(d)
        if names & {"pyproject.toml", "setup.py", "setup.cfg", "requirements.txt"}:
            checks += python_checks(d)
        if "go.mod" in names:
            checks += go_checks(d)
        if "Cargo.toml" in names and not any(
                (p / "Cargo.toml").exists() for p in d.parents if p == root or root in p.parents):
            checks += rust_checks(d)  # outermost crate/workspace only, members are covered
        if "Makefile" in names:
            checks += make_checks(d)
        rel = str(d.relative_to(root)) or "."
        seen = set()
        for kind, cmd in checks:
            if cmd not in seen:
                seen.add(cmd)
                found.append({"dir": rel, "kind": kind, "cmd": cmd})
    if not any(c["kind"] == "test" for c in found):
        print("WARNING: no test command detected", file=sys.stderr)
    print(json.dumps(found, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
