# Vue / Nuxt reference

Read `../javascript-typescript.md` first.

## Finding candidates

- `vue-tsc --noEmit` for SFC type errors; `eslint-plugin-vue` (`vue/no-unused-components`, `vue/no-unused-vars`, `vue/no-unused-properties`, `vue/no-unused-refs`).
- `knip` (has Vue/Nuxt plugins) if installed.

## Dynamic-usage traps

- **Templates reference script symbols by name**: a function or ref "unused" in `<script setup>` may be used in `<template>`. Search the template of the same file.
- **Auto-imports** (`unplugin-auto-import`, `unplugin-vue-components`, Nuxt): components, composables and utils are used without import statements. Check `components.d.ts`, `auto-imports.d.ts`, `.nuxt/types`.
- **Nuxt file conventions**: `pages/`, `layouts/`, `middleware/`, `plugins/`, `server/api/`, `server/routes/`, `server/middleware/`, `composables/`, `utils/`, `app.config.ts`, `error.vue` are used by path or name. Component names derive from the folder path (`components/base/Button.vue` → `<BaseButton>`).
- Global registration (`app.component('X', ...)`), dynamic `<component :is="name">`, async components.
- `defineExpose` members used by parents via template refs; `provide`/`inject` keys; emitted events (`defineEmits`) listened to by parents as `@event-name` (kebab vs camel case!); props consumed by parents; named and scoped slots.
- Pinia stores accessed via `storeToRefs` or `store[actionName]`; Vue Router route `name`s used in `router.push({ name })` strings.
- Directives registered globally (`v-focus`).

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `computed(() => props.x)` only to rename a prop | `props.x` in template / script | keep if needed to preserve reactivity when destructuring |
| `ref` + `watch` mirroring another source | `computed` | `watch` with `immediate`/`flush` options has timing semantics |
| `watch(src, () => { other.value = f(src.value) })` | `const other = computed(() => f(src.value))` | only if `other` is never written elsewhere |
| `defineProps` + `withDefaults` (Vue ≥ 3.5) | reactive props destructure with defaults | only if the project already uses 3.5+ and the style is accepted |
| `v-if="x" ... v-if="!x"` | `v-if` / `v-else` | |
| `:prop="true"` | `prop` | boolean props only |
| `@click="handle()"` | `@click="handle"` | `handle` will receive the event |
| `v-bind:x` / `v-on:x` | `:x` / `@x` | |
| `:x="x"` (Vue ≥ 3.4) | `:x` same-name shorthand | check Vue version |
| `this.$emit` in Options API duplicated across mixins | composable | do not migrate Options → Composition project-wide (out of scope) |
| `defineEmits` runtime declaration + separate TS types | type-only declaration | |

## Vue-specific slop

- Wrapper components that only forward all props/slots to a single child (`v-bind="$attrs"`) with no added behavior.
- Composables that wrap a single `ref` with no logic, duplicated across features.
- Empty `onMounted`, empty `<style scoped>`, empty `<script>` blocks.
- Duplicate Pinia getters that recompute the same value under different names.
- Unused CSS in `<style scoped>`: a selector that matches nothing in the component's template (beware classes added dynamically via `:class` strings and child components with `:deep()`).
- Mixed Options and Composition API in the same component — report, do not migrate.
