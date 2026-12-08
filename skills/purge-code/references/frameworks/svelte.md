# Svelte / SvelteKit reference

Read `../javascript-typescript.md` first.

## Finding candidates

- `svelte-check` (types + unused CSS selectors + a11y warnings), `eslint-plugin-svelte`.
- Compiler warnings: `css_unused_selector`, `export_let_unused`, `unused-export-let`.

## Dynamic-usage traps

- Script symbols used only in the markup of the same `.svelte` file.
- **SvelteKit file conventions**: `+page.svelte`, `+page.ts/js`, `+page.server.ts`, `+layout.*`, `+server.ts`, `+error.svelte`, `hooks.server.ts`, `hooks.client.ts`, `params/` matchers. Exports like `load`, `actions`, `prerender`, `ssr`, `csr`, `trailingSlash`, `entries`, `GET`/`POST` handlers are read by the framework.
- Form actions referenced by `action="?/name"` strings.
- `$lib` alias imports; `$app/*` and `$env/*` modules.
- Props (`$props()` / `export let`) set by parents; snippets and slots; component events (`createEventDispatcher` names listened to as `on:name`).
- Context keys (`setContext`/`getContext`), stores subscribed with the `$store` auto-subscription syntax (search for `$storeName` in markup).
- `<svelte:component this={...}>` / dynamic components.

## Idiomatic reductions (Svelte 5 runes)

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `$effect(() => { y = f(x) })` | `let y = $derived(f(x))` | only if `y` is never assigned elsewhere |
| `$derived.by(() => { return expr })` | `$derived(expr)` | |
| `$state` that is never reassigned or mutated | plain `const` | reactivity is lost only if it was never changed |
| Writable store used inside one component only | `$state` | only if the project uses Svelte 5; store API consumers elsewhere |
| `on:click={() => handle()}` | `onclick={handle}` (Svelte 5) / `on:click={handle}` | do not mix syntaxes against project style |
| `{#if a}...{/if}{#if !a}...{/if}` | `{#if a}...{:else}...{/if}` | |
| `class={cond ? 'x' : ''}` | `class:x={cond}` | |
| `bind:value` + `on:input` that sets the same variable | `bind:value` only | |
| `prop={prop}` | `{prop}` shorthand | |

## Idiomatic reductions (Svelte 4)

- `$: y = f(x)` duplicating a value computed elsewhere → reuse.
- `$:` blocks with no reactive dependencies → plain statements.
- Do not migrate Svelte 4 → 5 syntax as part of the purge.

## Svelte-specific slop

- `onMount` that only sets initial state available synchronously.
- `load` functions that fetch data then re-fetch the same data in the component.
- Duplicated `+page.server.ts` logic across sibling routes → shared `$lib/server` function.
- Unused CSS selectors flagged by `svelte-check` (beware `:global()` and classes set dynamically).
- Wrapper components forwarding `{...$$props}` / `{...rest}` with nothing added.
