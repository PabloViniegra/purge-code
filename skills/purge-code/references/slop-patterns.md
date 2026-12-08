# AI-slop patterns (language-agnostic)

Catalog of patterns that inflate AI-generated code. Each entry: what it looks like, the reduction, and the trap to watch for.

## Contents

1. Duplication
2. Needless abstraction
3. Defensive noise
4. Dead code
5. Comment and documentation noise
6. Type noise
7. Control-flow verbosity
8. How to find them

## 1. Duplication

- **Re-implemented helpers.** The same utility (date formatting, slugify, retry, deep clone, `isEmpty`) written several times in different files, often with slightly different names. → Keep one, point callers to it.
  *Trap:* check edge cases and defaults are truly identical before merging.
- **Re-implemented standard library.** Hand-written versions of what the language or an already-installed dependency provides. → Use the built-in.
  *Trap:* do not add new dependencies (out of scope).
- **Copy-pasted blocks with one varying value.** → Extract a loop, table or a single parametrized function, only if the result is shorter.
- **Parallel constants.** Same literal (URL, status list, regex) declared in many files. → One constant.
- **Duplicated validation** at every layer for the same input. → Keep it at the boundary where input enters.
  *Trap:* validation at a public API boundary stays.

## 2. Needless abstraction

- **Pass-through wrappers.** A function/class/method that only forwards arguments to another. → Call the target directly.
- **Single-implementation interfaces / abstract base classes** with no second implementation, no tests using a fake, and no plugin point. → Use the concrete type.
  *Trap:* interfaces used for mocking in tests or at package boundaries stay.
- **Factories, builders, managers, services** that wrap a constructor or a single function. → Construct directly.
- **Single-use trivial helpers** (`getUserName(user) { return user.name }`). → Inline.
- **Config objects for one value**, option bags never used with more than defaults.
- **Classes with only static methods** or a constructor + one method. → Plain functions (if the language idiom allows).

## 3. Defensive noise

- **Checks for impossible states** already excluded by types, by the caller, or by an earlier check (null-checks on non-nullable values, re-checking a validated value).
- **try/catch that rethrows unchanged**, or wraps code that cannot throw. A catch that only logs and rethrows is report-only.
  *Trap:* a catch that changes the error type/message, or logs anything, is behavior.
- **Redundant default values** equal to the language default.
- **Early-return guards repeated** in each function of a call chain for the same condition.

## 4. Dead code

- Unused imports, variables, parameters (private functions only), functions, classes, files, exports.
- Commented-out code blocks.
- Branches on constants or feature flags that are permanently fixed.
- `TODO` scaffolding: empty functions, placeholder classes, unused enum members, unused types.
- Debug leftovers: `print`/`console.log`/`fmt.Println` used for debugging. Report only: any output can be observed, and stdout in a CLI is behavior. Remove only inside code that is provably unreachable or only used by tests.

## 5. Comment and documentation noise

- Comments that restate the next line (`// increment counter`, `# return the result`).
- Section banners and decorative separators in short files.
- Docstrings/JSDoc that only repeat the function name and parameter names, or document types already in the signature.
- Change-log comments in code (`// Updated by AI to fix...`, `// New implementation`).

Keep: comments that explain *why*, non-obvious constraints, links to issues/specs, license headers, directives (`eslint-disable`, `# type: ignore`, `//go:build`, `# noqa`, `@ts-expect-error`).

## 6. Type noise

- Annotations on locals the compiler infers trivially.
- Casts to the type the value already has, double casts, `as unknown as X` chains that are not needed.
- Duplicate type definitions describing the same shape. → One type.
- Explicit generic arguments that inference already resolves.

Keep: annotations on public signatures, annotations that widen/narrow intentionally, types needed for declaration emit.

## 7. Control-flow verbosity

- `if (cond) return true; else return false;` → `return cond` (preserve boolean coercion semantics).
- `else` after `return`/`throw`/`continue`/`break`.
- Temporary variable assigned then immediately returned.
- Manual loops building a collection → map/filter/comprehension idiom (if equally readable and eager/lazy semantics match).
- Nested ifs that collapse into one condition or a guard clause.
- Switch/if chains mapping keys to values → lookup table.

## 8. How to find them

- Use the project's existing tooling first (linters with unused rules, compiler warnings) — run them read-only to list candidates.
- Similar-block detection: search for distinctive lines that appear in several files; compare functions with similar names (`format*`, `*Helper`, `*Utils`, `utils.*`, `helpers.*`, `common.*`).
- For each candidate symbol, search the name as a raw string across the full repo, including non-code files.
- Prefer many small verified removals over one sweeping rewrite.
