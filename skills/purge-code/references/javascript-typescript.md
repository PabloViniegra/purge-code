# JavaScript / TypeScript reference (language core)

Language-level rules shared by every JS/TS project. Read the framework file in `frameworks/` as well.

## Finding candidates

- `tsc --noEmit --noUnusedLocals --noUnusedParameters` (ad hoc; do not edit `tsconfig`).
- ESLint with the existing config: `no-unused-vars`, `no-useless-*`, `@typescript-eslint/no-unnecessary-type-assertion`, `no-unnecessary-condition`, `prefer-optional-chain`.
- Biome (`biome lint`) if the project uses it instead of ESLint.
- `knip` or `ts-prune` if already installed: unused files and exports. Do not install new tools without asking.

## Dynamic-usage traps

- `package.json` `main`, `module`, `exports`, `bin`, `types` define public entry points; barrel `index.ts` files re-export public API.
- Dynamic `import()` with template strings, `import.meta.glob`, `require(variable)`.
- Property access by computed key (`obj[name]()`), handler maps, event names as strings.
- Path aliases (`@/`, `~/`) — search by alias and by relative path.
- Config files that reference modules by path (`vite.config`, `jest.config`, `tailwind.config` `content`, ESLint plugins, Storybook `stories` globs).
- `declare global`, module augmentation and `.d.ts` files: types consumed without imports.
- Side-effect imports (`import './polyfills'`) — never "unused".

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `if (x !== null && x !== undefined) x.y()` | `x?.y()` | only when there is no else branch |
| `x !== null && x !== undefined ? x : d` | `x ?? d` | not `x \|\| d` unless falsy values also mean "missing" |
| `if (!a.b) a.b = v` | `a.b ??= v` / `a.b \|\|= v` | same truthiness caveat |
| `const r = []; for (...) r.push(f(x))` | `xs.map(f)` | keep the loop if it has `await`, `break` or early `return` |
| `xs.forEach(...)` building an object | `Object.fromEntries(xs.map(...))` | |
| `Object.keys(o).forEach(k => ... o[k])` | `for (const [k, v] of Object.entries(o))` | |
| `xs.map(x => f(x))` | `xs.map(f)` | only if `f` ignores extra args (`map` passes the index — `parseInt`!) |
| `.then().catch()` in an `async` function | `await` + `try` | keep error semantics |
| `s.indexOf(x) !== -1` | `s.includes(x)` | `NaN` behaves differently for arrays |
| `xs[xs.length - 1]` | `xs.at(-1)` | check target/runtime supports ES2022 |
| `JSON.parse(JSON.stringify(o))` | `structuredClone(o)` | different handling of `Date`, `undefined`, functions — behavior! only if data is plain JSON |
| Field-by-field object copies | spread / destructuring | spread is shallow |
| `function` + `.bind(this)` | arrow function | `arguments` and `new` differ |

## Type noise

- `const x: string = "a"` → `const x = "a"` (keep on `let` when widening is intended).
- `as X` where the value is already `X`; `as unknown as X` when one cast or none suffices.
- Duplicate `interface`/`type` declarations of the same shape across files → one type.
- `enum` + parallel string union + parallel constant array → one source of truth (`as const` array + derived type), only if not public API.
- Explicit generics that inference resolves (`useState<string>("")`).
- Explicit return types on private one-liners — keep them on exports if a lint rule (`explicit-module-boundary-types`) requires them.
- `any` → do not "fix" types as part of the purge; it is not a reduction.

## JS/TS-specific slop

- Utility files re-implementing `lodash`-style helpers already provided by the language (`isEmpty`, `uniq`, `groupBy` → `Object.groupBy` if the target supports it).
- `try { ... } catch (e) { throw e }` duplicated at every layer. `catch (e) { console.error(e); throw e }` is report-only, because removing it changes output.
- `console.log` debugging leftovers: report only (see `slop-patterns.md`).
- Classes with only static members → plain exported functions.
- Constants objects duplicated between frontend and backend packages of a monorepo → keep (cross-package changes are high risk) and report.
