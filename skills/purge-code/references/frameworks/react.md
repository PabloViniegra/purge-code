# React / Next.js reference

Read `../javascript-typescript.md` first.

## Finding candidates

- `eslint-plugin-react-hooks` (`exhaustive-deps`, `rules-of-hooks`) and `eslint-plugin-react` reports.
- `knip` (understands Next.js, Remix, Vite entry points) if installed.
- Search for components exported but never rendered: search `<ComponentName` and `ComponentName` as plain strings (lazy imports, MDX, Storybook).

## Dynamic-usage traps

- **Next.js App Router file conventions**: `page`, `layout`, `template`, `loading`, `error`, `not-found`, `route`, `default`, `middleware`, `instrumentation`, `opengraph-image`, `sitemap`, `robots` files are entry points used by path. Their **default export** and named exports like `generateMetadata`, `generateStaticParams`, `metadata`, `revalidate`, `dynamic`, `runtime` are read by the framework.
- **Pages Router**: `pages/**`, `getServerSideProps`, `getStaticProps`, `getStaticPaths`, `_app`, `_document`, `api/**`.
- **Server Actions**: functions in `'use server'` files are called from forms/clients by reference; `'use client'` / `'use server'` directives are behavior — never remove.
- Remix / React Router framework mode: `loader`, `action`, `meta`, `links`, `ErrorBoundary` exports.
- `React.lazy(() => import(...))`, MDX components maps, Storybook stories, component registries keyed by string (CMS block renderers).
- Context providers: a `Provider` with no visible consumer in the same file may be consumed via a custom hook elsewhere.
- `forwardRef`/`ref` props, `displayName` (used by devtools and some tests).

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `useState` + `useEffect` that sets it from props/other state | compute during render (or `useMemo` if expensive) | removes an extra render — verify no effect relies on the intermediate state |
| `useEffect(() => { setX(f(y)) }, [y])` | `const x = f(y)` | same as above |
| `{cond ? <A/> : null}` | `{cond && <A/>}` | `cond` must be boolean — `0 && <A/>` renders `0` |
| `<Fragment>` with one child / `<div>` used only as wrapper | remove wrapper | only if not affecting layout/CSS selectors |
| `<React.Fragment>` without `key` | `<>...</>` | keep the long form when a `key` is needed |
| `props.a`, `props.b` repeated | destructure in signature | |
| `onClick={() => handle()}` | `onClick={handle}` | only if `handle` ignores the event argument |
| `const [s, setS] = useState(); setS(s + 1)` duplicated logic | functional update `setS(v => v + 1)` | not a reduction by itself; only to merge duplicates |
| Multiple `useState` updated together | single `useReducer` or object state | only if it removes code; otherwise skip |
| Manual `fetch` + loading/error state in many components | reuse the project's existing data hook (SWR/React Query/custom) | do not introduce a new library |
| `React.FC<Props>` | typed props in the signature | style only; apply if the codebase is mixed and it shortens code |
| `defaultProps` on function components | default parameters | `defaultProps` is removed for function components in React 19 |

## Memoization

- `useMemo`/`useCallback`/`React.memo` on cheap values or components without memoized children are slop — but removal can change re-render behavior and effect dependencies.
- If the **React Compiler** is enabled (`babel-plugin-react-compiler` / `reactCompiler: true` in `next.config`), manual memoization is largely redundant: medium risk.
- Without the compiler: remove only when the memoized value is not a dependency of an effect, not passed to a `memo` child, and not a context value. Otherwise high risk.

## React-specific slop

- Wrapper components that only forward all props to one child with nothing added.
- Custom hooks that wrap a single `useState` with no logic (`useToggle` duplicated in several files → keep one).
- `useEffect` with an empty body. An effect that only logs is report-only.
- Prop drilling helpers duplicated per page; duplicated `types.ts` per feature describing the same API response.
- Next.js: `'use client'` added to every file — removing it changes bundling and can break hooks; report, do not remove (high risk).
- Next.js: API route handlers that only proxy to another internal function also used by Server Components — keep the route if external clients call it.
