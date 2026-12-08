---
name: purge-code
description: Audit and simplify a codebase in verified batches while preserving observable behavior. Use for requests to clean up, simplify or shrink code, reduce LOC, or remove dead or unused code, duplication, unnecessary abstractions or AI-generated slop in JavaScript, TypeScript (including Vue 2 and Vue 3), Python, Go, Rust and Java projects.
metadata:
  version: 1.1.0
---

# purge-code

Shrink a codebase as much as possible **without changing observable behavior**. Every deletion must be justified, verified by the project's own checks, and reversible.

## Objectives

1. **Less code, same behavior.** Net reduction of lines of code (LOC) is the primary metric; passing checks is the non-negotiable constraint.
2. **Kill AI slop.** Duplicated helpers, defensive code for impossible cases, wrapper layers that only forward calls, comments that restate the code, redundant types and casts.
3. **Idiomatic, not clever.** Shorter syntax only when it is the idiom of the language and equally or more readable. Never code-golf.
4. **Traceable.** The user gets a plan before changes, a checkpoint between batches, and a final report with before/after metrics.

## Scope

In scope:

- **Duplication & syntax** — merge duplicated logic, inline single-use trivial helpers, remove pass-through wrappers and premature abstractions, replace verbose patterns with idiomatic shorter forms.
- **Dead code** — unused functions, exports, files, variables, parameters, imports, unreachable branches, permanently-on/off flags, commented-out code.
- **Noise** — comments that restate code, empty/boilerplate docstrings, redundant type annotations and casts, needless `else` after `return`, redundant null checks.

Out of scope (never do these):

- Changing public API surface: exported signatures of libraries, HTTP routes, CLI flags, config keys, event names, DB schemas, serialized formats.
- Changing user-visible strings, error messages, log messages, status codes or error types. Removing log or console output is report-only, including debug prints, unless the code is provably unreachable or only used by tests.
- Dependency or build-config changes (adding, removing or swapping packages).
- Touching tests' assertions or deleting tests. Tests are the safety net. Pure duplication cleanup in test helpers is allowed only if the test count and assertions stay identical.
- Generated, vendored or migration files, lockfiles, `dist/`, `build/`.
- Formatting-only "reductions" (joining lines, removing blank lines, cramming expressions). LOC is counted by `scripts/loc_report.py`, which counts nonblank, noncomment lines.
- Performance or behavior "improvements". If a bug is found, report it — do not fix it as part of the purge.

## Workflow

Set `SKILL_DIR` to the installed directory containing this file and `ROOT` to the absolute target project path. Create a fresh temporary directory outside the project and set `RUN_DIR` to its path. Phases 0–3 never modify source files.

### Phase 0 — Preflight

1. Confirm the target root with the user if ambiguous (monorepo: ask which packages).
2. If the project is a git repo, check `git status`. Record existing edits. Skip overlapping changes if ownership is unclear.
3. Detect the verification commands:
   ```bash
   python3 "$SKILL_DIR/scripts/detect_checks.py" "$ROOT"
   ```
   Run each command from its `dir`, which is relative to `ROOT` and may point above it when `ROOT` is a module of a larger Maven or Gradle build. Review the output; adjust or add commands from the README/CI config (`.github/workflows`, `Makefile`) if the detector missed any. Confirm the final list with the user.

   **Checks must not modify files.** Read the body of every script or make target before running it. The detector sets `"may_modify": true` when it sees fixing flags, but it cannot see through nested scripts. Replace or drop any command that fixes or formats (`eslint --fix`, `prettier --write`, `black`, `ruff format`, `spotless:apply`, `vue-cli-service lint` without `--no-fix`) with its read-only form (`--check`, `--no-fix`, `spotless:check`).
4. Run every check once to get a **green baseline**. Afterwards, confirm with `git status` (or file checksums outside git) that no file changed; if one did, find the mutating command, fix the list and restore the file. If something already fails, record it as pre-existing, show it to the user, and ask whether to continue (failures that were red before must not get worse; nothing green may turn red).
5. **No tests found?** Tell the user plainly. Without tests, restrict the purge to the low-risk tier (see Risk tiers) unless the user explicitly accepts more.

### Phase 1 — Baseline metrics

```bash
python3 "$SKILL_DIR/scripts/loc_report.py" "$ROOT" --save "$RUN_DIR/baseline.json"
```

Keep the snapshot for the final comparison.

### Phase 2 — Discovery

Build a mental map before judging anything as dead or duplicated:

- **Entry points**: `main`, app factories, route registration, CLI commands, workers, cron jobs, `package.json` `main`/`exports`/`bin`, `Cargo.toml` `[lib]`/`[[bin]]`, Java `main` methods and `@SpringBootApplication` classes, router configs and component registration.
- **Public surface**: anything exported from a package's public entry, anything consumed by another repo or service.
- **Dynamic usage** — the main source of false "dead code": string-based imports, reflection, dependency injection, decorators and registries, templates referencing members by name, auto-imports, code generation, build tags and features, implicit interface implementations, serializers, plugins loaded by name and file-based framework conventions. Each reference below lists the stack-specific traps.

Identify the stack from manifests (`package.json` dependencies, `pyproject.toml`, `go.mod`, `Cargo.toml`, `pom.xml`, `build.gradle(.kts)`) and read only the references that apply, before analysis:

| Stack detected | Read |
|---|---|
| Any | `references/slop-patterns.md` (always) |
| JS / TS | `references/javascript-typescript.md` + the framework file(s) below |
| `react`, `next`, `@remix-run/*`, `react-router` | `references/frameworks/react.md` |
| `vue`, `nuxt` (Vue 2 or 3) | `references/frameworks/vue.md` |
| `@angular/core` | `references/frameworks/angular.md` |
| `svelte`, `@sveltejs/kit` | `references/frameworks/svelte.md` |
| `express`, `@nestjs/core`, `fastify`, `hono`, `koa` | `references/frameworks/node-backend.md` |
| Python | `references/python.md` |
| Go | `references/go.md` |
| Rust | `references/rust.md` |
| Java (`pom.xml`, `build.gradle(.kts)`) | `references/java.md` |
| Kotlin | the JVM framework traps in `references/java.md`, plus Kotlin idioms |

Monorepos often mix several stacks — read every file that applies. For other languages or frameworks, apply `slop-patterns.md` plus the language's own idioms, and look up the framework's file-based conventions before calling anything dead.

### Phase 3 — Analysis and plan (checkpoint)

For each finding record: category, files, risk tier, estimated LOC saved, and the evidence (e.g. "0 references across repo incl. templates and strings").

Prove dead code with search, not intuition. Search the identifier as a plain string across the whole repo (including templates, configs, YAML, HTML, SQL, docs), not just via imports. If any dynamic reference is possible, the item is **not** dead — downgrade it to "needs confirmation". Code referenced only by tests also goes to "needs confirmation": removing it would require deleting tests.

Present the plan to the user as a compact table grouped into batches, ordered by risk (low first) then by LOC saved:

| Batch | Category | Risk | Files | Est. LOC saved |
|---|---|---|---|---|

List separately the items that need the user's confirmation (possible dynamic use, possible external consumers). **Wait for approval** before Phase 4. The user may drop or reorder batches.

### Phase 4 — Apply in batches

For each approved batch:

1. Before editing, save a restore point in `RUN_DIR/batch-N/`: copy every file the batch will modify or delete, and list the files it will create. Then apply only that batch's changes. One category per batch; keep batches small enough to review (roughly ≤ 15 files).
2. Run all verification commands. Confirm with `git status` that the checks themselves changed nothing outside the batch.
3. **Green** → record the batch result and move on.
   **Red** → revert only that batch from its restore point: copy the saved files back and delete the files it created. This preserves earlier batches and user changes. Then either split the batch to isolate the failing change and retry, or drop the offending item and note why. Never "fix" a test to make it pass.
4. Every 2–3 batches, or after any revert, give the user a short checkpoint: what was applied, LOC saved so far, anything dropped. Continue unless the user stops you.

Do not commit unless the user asks. If they want commits, make one commit per batch with a message like `purge: remove dead exports in api/ (-120 LOC)`.

### Phase 5 — Final report

```bash
python3 "$SKILL_DIR/scripts/loc_report.py" "$ROOT" --compare "$RUN_DIR/baseline.json"
```

Report to the user:

- Total LOC before → after, delta and % per language.
- Per-batch summary: category, files touched, LOC removed.
- Items skipped or reverted, with the reason.
- Items needing human confirmation (possible dynamic use, public API candidates for deprecation).
- Bugs or suspicious code noticed but intentionally not changed.
- Confirmation that all verification commands are green (and which were red before the run).

Remove only the temporary files created for this run unless the user wants to keep them.

## Risk tiers

- **Low** — unused imports/locals, commented-out code, restating comments, empty docstrings, redundant type annotations the compiler infers, `else` after `return`, idiomatic one-to-one syntax rewrites inside a function body.
- **Medium** — removing unused private functions/files, inlining single-use helpers, merging duplicated private logic, removing pass-through wrappers, removing defensive checks proven unreachable by types.
- **High** — removing exports or anything possibly referenced dynamically, merging duplicates across modules with subtly different behavior, simplifying error handling, touching concurrency, initialization order or side effects.

High-risk items always require explicit user confirmation, even after plan approval.

## Equivalence rules

Before each rewrite, check that the shorter form preserves:

- Evaluation order and side effects (including short-circuiting and how many times an expression is evaluated).
- Truthiness semantics (`0`, `""`, empty collections vs `null`/`None`/`nil`). `a || b` and `a ?? b` are not interchangeable.
- Exceptions/errors raised, their types and messages, and error wrapping.
- Mutation vs copy (in-place sort vs sorted copy, shared references).
- Laziness (generators/iterators vs lists), async boundaries and `await` timing.
- Return types and `undefined`/`None` returns that callers might rely on.

When "duplicates" differ in any detail (edge case, default value, error message), they are not duplicates. Either keep both or unify with an explicit parameter only if the result is shorter overall and clearly equivalent.

## Readability guard

Reject a change if the shorter version:

- needs a comment to explain what the longer one said plainly;
- nests ternaries/comprehensions more than one level;
- replaces a named function with a cryptic expression used in several places;
- trades a clear name for a shorter one just to save characters.
