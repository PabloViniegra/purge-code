#!/usr/bin/env python3
"""Detect the verification commands (test, lint, typecheck, build) of a project.

Usage: detect_checks.py <root>

Prints JSON: [{"dir": ..., "kind": ..., "cmd": ..., "may_modify"?: true}, ...]
"dir" is relative to <root> and may point above it when <root> is a module of a
larger build. Detection only — it never runs anything. Review the list before
using it. Standard library only.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "target", ".venv", "venv", "__pycache__"}
NPM_KINDS = {
    "test": "test", "test:unit": "test", "lint": "lint",
    "typecheck": "typecheck", "type-check": "typecheck", "check-types": "typecheck",
    "tsc": "typecheck", "check": "typecheck", "build": "build",
}
GRADLE_SETTINGS = {"settings.gradle", "settings.gradle.kts"}
GRADLE_BUILD = {"build.gradle", "build.gradle.kts"}
MAKEFILES = ("GNUmakefile", "makefile", "Makefile")
LOCKFILES = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun"),
             ("package-lock.json", "npm"))
MUTATING = re.compile("|".join((
    r"--fix(?![\w-])", r"--write\b", r"(?:^|\s)-w(?:\s|$)", r"\bvue-cli-service\s+lint\b(?!.*--no-fix)",
    r"\bblack\b(?!.*--check)", r"\bruff\s+format\b(?!.*--check)", r"\bisort\b(?!.*--check)",
    r"spotless:apply|spotlessApply", r"\bcargo\s+fmt\b(?!.*--check)", r"\bgo\s+fmt\b",
)), re.M)


def read_text(path: Path) -> str:
    try:
        return path.read_text(errors="ignore")
    except OSError:
        return ""


def ancestors(d: Path, bound: Path) -> list[Path]:
    """Parents of d up to and including bound, nearest first."""
    if d == bound or bound not in d.parents:
        return []
    out = []
    for p in d.parents:
        out.append(p)
        if p == bound:
            break
    return out


def inside(d: Path, root: Path) -> bool:
    return d == root or root in d.parents


def find_up(d: Path, bound: Path, names) -> Path | None:
    for p in [d, *ancestors(d, bound)]:
        if any((p / n).exists() for n in names):
            return p
    return None


def node_checks(d: Path, bound: Path) -> list[tuple[str, str, str]]:
    try:
        pkg = json.loads((d / "package.json").read_text())
    except (OSError, ValueError):
        return []
    if not isinstance(pkg, dict):
        return []
    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    lock_dir = find_up(d, bound, [n for n, _ in LOCKFILES])
    pm = next((m for n, m in LOCKFILES if lock_dir and (lock_dir / n).exists()), "npm")
    out, kinds = [], set()
    for name, kind in NPM_KINDS.items():
        if name in scripts and kind not in kinds:
            kinds.add(kind)
            out.append((kind, f"{pm} run {name}", script_body(scripts, name)))
    deps = {}
    for key in ("dependencies", "devDependencies"):
        if isinstance(pkg.get(key), dict):
            deps.update(pkg[key])
    runner = "npx" if pm == "npm" else f"{pm} exec"
    if "test" not in kinds and "@angular/core" in deps and (d / "angular.json").exists():
        out.append(("test", f"{runner} ng test --watch=false", ""))
    if "typecheck" not in kinds:
        if "svelte-check" in deps:
            out.append(("typecheck", f"{runner} svelte-check", ""))
        elif "@angular/core" in deps and "build" not in kinds:
            out.append(("typecheck", f"{runner} ng build", ""))
        elif "vue-tsc" in deps:
            out.append(("typecheck", f"{runner} vue-tsc --noEmit", ""))
        elif "typescript" in deps and (d / "tsconfig.json").exists():
            out.append(("typecheck", f"{runner} tsc --noEmit", ""))
    return out


def script_body(scripts: dict, name: str, depth: int = 0) -> str:
    body = scripts.get(name)
    if not isinstance(body, str):
        return ""
    if depth < 3:
        for ref in re.findall(r"\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?([\w:.-]+)", body):
            if ref != name and ref in scripts:
                body += "\n" + script_body(scripts, ref, depth + 1)
    return body


def python_checks(d: Path) -> list[tuple[str, str, str]]:
    out = []
    text = "".join(read_text(d / f).lower() for f in
                   ("pyproject.toml", "setup.cfg", "tox.ini", "pytest.ini", "requirements-dev.txt", "requirements.txt"))
    pyproject = {}
    if tomllib and (d / "pyproject.toml").exists():
        try:
            pyproject = tomllib.loads((d / "pyproject.toml").read_text())
        except (ValueError, OSError):
            pass
    tools = pyproject.get("tool", {})
    prefix = "uv run " if (d / "uv.lock").exists() else "poetry run " if (d / "poetry.lock").exists() else ""
    if "pytest" in text or "pytest" in tools or (d / "tests").is_dir() or (d / "conftest.py").exists():
        out.append(("test", f"{prefix}pytest -q", ""))
    if "ruff" in text or "ruff" in tools or (d / "ruff.toml").exists():
        out.append(("lint", f"{prefix}ruff check .", ""))
    elif "flake8" in text or (d / ".flake8").exists():
        out.append(("lint", f"{prefix}flake8", ""))
    mypy_ini = read_text(d / "mypy.ini") + read_text(d / "setup.cfg")
    if "mypy" in text or "mypy" in tools or (d / "mypy.ini").exists():
        has_files = "files" in tools.get("mypy", {}) or re.search(r"^\s*files\s*=", mypy_ini, re.M)
        out.append(("typecheck", f"{prefix}mypy" if has_files else f"{prefix}mypy .", ""))
    elif "pyright" in text or (d / "pyrightconfig.json").exists():
        out.append(("typecheck", f"{prefix}pyright", ""))
    return out


def go_checks(d: Path) -> list[tuple[str, str, str]]:
    out = [("build", "go build ./...", ""), ("typecheck", "go vet ./...", ""), ("test", "go test ./...", "")]
    if any((d / f).exists() for f in (".golangci.yml", ".golangci.yaml", ".golangci.toml")):
        out.append(("lint", "golangci-lint run", ""))
    elif (d / "staticcheck.conf").exists():
        out.append(("lint", "staticcheck ./...", ""))
    return out


def rust_checks() -> list[tuple[str, str, str]]:
    return [
        ("build", "cargo check --all-targets", ""),
        ("lint", "cargo clippy --all-targets -- -D warnings", ""),
        ("test", "cargo test", ""),
    ]


def cargo_workspace_owner(d: Path, bound: Path) -> Path | None:
    """Nearest ancestor workspace that lists d as a member, or None."""
    if tomllib is None:
        return find_up(d.parent, bound, ["Cargo.toml"]) if d != bound else None
    for p in ancestors(d, bound):
        if not (p / "Cargo.toml").exists():
            continue
        try:
            ws = tomllib.loads((p / "Cargo.toml").read_text()).get("workspace")
        except (ValueError, OSError):
            continue
        if not isinstance(ws, dict):
            continue
        rel = d.relative_to(p).as_posix()
        if any(fnmatch.fnmatch(rel, m) for m in ws.get("members", [])) and \
                not any(fnmatch.fnmatch(rel, e) for e in ws.get("exclude", [])):
            return p
    return None


def maven_parent(d: Path, bound: Path) -> Path | None:
    """Nearest ancestor pom that lists d as a module, or None."""
    for p in ancestors(d, bound):
        if (p / "pom.xml").exists():
            modules = re.findall(r"<module>\s*([^<]+?)\s*</module>", read_text(p / "pom.xml"))
            return p if any((p / m).resolve() == d for m in modules) else None
    return None


def gradle_parent(d: Path, bound: Path) -> Path | None:
    """Settings directory that includes d as a subproject, or None if d is its own build."""
    if any((d / f).exists() for f in GRADLE_SETTINGS):
        return None
    return find_up(d.parent, bound, GRADLE_SETTINGS) if d != bound else None


def top_of(d: Path, parent_fn) -> Path:
    while (p := parent_fn(d)) is not None:
        d = p
    return d


def make_checks(d: Path, makefile: str) -> list[tuple[str, str, str]]:
    text = read_text(d / makefile)
    rules = {}
    for m in re.finditer(r"^([A-Za-z][\w.-]*)\s*::?(?!=)([^\n]*)\n((?:\t[^\n]*\n?)*)", text, re.M):
        rules.setdefault(m.group(1), (m.group(2).split(), m.group(3)))

    def recipe(t: str, depth: int = 0) -> str:
        prereqs, body = rules.get(t, ([], ""))
        return body + "".join(recipe(p, depth + 1) for p in prereqs if depth < 3 and p in rules)

    return [(k, f"make {t}", recipe(t)) for t, k in
            (("test", "test"), ("lint", "lint"), ("typecheck", "typecheck"), ("check", "typecheck"))
            if t in rules]


def git_root(root: Path) -> Path:
    for p in (root, *root.parents):
        if (p / ".git").exists():
            return p
    return root


def detect(root: Path) -> list[dict]:
    bound = git_root(root)
    found: list[dict] = []
    delegated_mvn: dict[Path, list[str]] = {}

    def add(at: Path, checks):
        rel = os.path.relpath(at, root)
        for kind, cmd, body in checks:
            if any(c["dir"] == rel and c["cmd"] == cmd for c in found):
                continue
            entry = {"dir": rel, "kind": kind, "cmd": cmd}
            if MUTATING.search(body):
                entry["may_modify"] = True
            found.append(entry)

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(x for x in dirnames if x not in SKIP_DIRS and not x.startswith("."))
        d, names = Path(dirpath), set(filenames)
        if "package.json" in names:
            add(d, node_checks(d, bound))
        if names & {"pyproject.toml", "setup.py", "setup.cfg", "requirements.txt"}:
            add(d, python_checks(d))
        if "go.mod" in names:
            add(d, go_checks(d))
        if "Cargo.toml" in names:
            owner = cargo_workspace_owner(d, bound)
            if owner is None or not inside(owner, root):
                add(d, rust_checks())  # cargo resolves the enclosing workspace by itself
        if "pom.xml" in names:
            top = top_of(d, lambda x: maven_parent(x, bound))
            if top == d:
                add(d, [("test", f"{'./mvnw' if (d / 'mvnw').exists() else 'mvn'} -q verify", "")])
            elif not inside(top, root):
                # -pl does not include a module's children, so every module under root is listed.
                delegated_mvn.setdefault(top, []).append(d.relative_to(top).as_posix())
        if names & (GRADLE_SETTINGS | GRADLE_BUILD):
            parent = gradle_parent(d, bound)
            top = parent or d
            gradle = "./gradlew" if (top / "gradlew").exists() else "gradle"
            if parent is None:
                add(d, [("test", f"{gradle} check", "")])
            elif not inside(parent, root) and not any(
                    (p / f).exists() for p in ancestors(d, root) for f in GRADLE_BUILD):
                add(parent, [("test", f"{gradle} -p {d.relative_to(parent).as_posix()} check", "")])
        for mf in MAKEFILES:
            if mf in names:
                add(d, make_checks(d, mf))
                break

    for top, modules in delegated_mvn.items():
        mvn = "./mvnw" if (top / "mvnw").exists() else "mvn"
        add(top, [("test", f"{mvn} -q -pl {','.join(modules)} -am verify", "")])
    return found


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 1
    found = detect(root)
    if not any(c["kind"] == "test" for c in found):
        print("WARNING: no test command detected", file=sys.stderr)
    if any(c.get("may_modify") for c in found):
        print("WARNING: some commands may modify files; use their read-only form", file=sys.stderr)
    print(json.dumps(found, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
