# Vue / Nuxt reference (Vue 2 and Vue 3)

Read `../javascript-typescript.md` first.

## Version first

Find the installed `vue` version in the lockfile (`package.json` ranges can mislead) before applying any rule below:

- **Vue 2.0–2.6**: Options API only, unless `@vue/composition-api` is installed. Usually Nuxt 2, Vuex 3, `vue-template-compiler`, Vue CLI or webpack.
- **Vue 2.7**: Composition API and `<script setup>` are built in. Vue 3-only features such as `defineModel`, `v-model:arg`, fragments and `Teleport` are still unavailable.
- **Vue 3**: some rules depend on the minor version (3.3, 3.4, 3.5).

The version only gates the reductions table. Dynamic-usage traps depend on which features and libraries are present, because the Options API, mixins, Vuex and class components also exist in Vue 3 projects, and Pinia also runs on Vue 2. When unsure, apply the trap.

Never migrate between Vue versions, and never move code between the Options API and the Composition API. Both are out of scope.

## Finding candidates

- `eslint-plugin-vue` with the project's config. Preset names depend on the plugin version: in v10, `recommended`/`flat/recommended` target Vue 3 and `vue2-*` target Vue 2; in v9 and earlier, `vue3-*` target Vue 3 and the unprefixed presets target Vue 2. Do not change the preset.
- `vue/no-unused-components` and `vue/no-unused-vars` are in the presets. `vue/no-unused-properties` and `vue/no-unused-refs` are not; run them ad hoc without editing the config, e.g. `eslint --rule '{"vue/no-unused-properties":"warn","vue/no-unused-refs":"warn"}' src`.
- `vue-tsc --noEmit` for SFC type errors in Vue 3 projects and in Vue 2.7 projects with TypeScript. Vue 2.6 TypeScript projects usually rely on `vue-property-decorator` or `Vue.extend` and on the build's type checker (`fork-ts-checker-webpack-plugin`).
- `knip` (has Vue/Nuxt plugins) if installed.
- Vue CLI's `vue-cli-service lint` fixes files by default. Run it with `--no-fix` (see the mutating-checks rule in `SKILL.md`).

## Dynamic-usage traps

Always:

- **Templates reference script symbols by name**: a method, computed property, data field, or `<script setup>` binding that looks unused may appear in the `<template>`. Search the template of the same file, including `v-bind`, `v-on`, `v-model` and interpolations.
- **Kebab vs camel case**: `myProp` is passed as `my-prop`, `MyButton` is used as `<my-button>`, `updateValue` is emitted or listened to as `update-value`. Search both forms.
- Global registration (`Vue.component`, `app.component`), dynamic `<component :is="name">`, async components, `require.context` or `import.meta.glob` component loaders.
- Props consumed by parents, emitted events listened to by parents (`emits`/`defineEmits`, `update:modelValue`, `update:x`), named and scoped slots, `provide`/`inject` keys.
- **Parent access by name**: `this.$refs.child.method()`, template refs, `$parent`, `$root`, and `$children` (Vue 2). In Vue 3, `expose`/`defineExpose` lists the members parents may use.
- **Global properties**: `Vue.prototype.$x`, `app.config.globalProperties.$x`, Nuxt `inject('x')`/`provide` in plugins (`this.$x`, `context.$x`, `useNuxtApp().$x`).
- Vue Router route `name`s used in `router.push({ name })` strings and in `<router-link :to="{ name }">`, plus lazy route components loaded by path.
- Globally registered directives (`v-focus`) and plugins installed with `Vue.use`/`app.use`.
- Auto-imports (`unplugin-auto-import`, `unplugin-vue-components`, Nuxt) let components, composables and utils be used without import statements. Check `components.d.ts`, `auto-imports.d.ts` and `.nuxt/`.
- Nuxt file conventions use files by path or name: `pages/`, `layouts/`, `middleware/`, `plugins/`, `store/` (Nuxt 2), `server/`, `composables/` and `utils/` (Nuxt 3), `error.vue` (Nuxt 3) and `layouts/error.vue` (Nuxt 2). Component names derive from the folder path (`components/base/Button.vue` → `<BaseButton>`).

When the feature is present:

- **Mixins and `extends`**: a method, data field or lifecycle hook in a mixin is used by every component that lists the mixin and by their templates. A component method may override a mixin method with the same name. Search all components that include the mixin before removing anything.
- **Filters** (Vue 2: `Vue.filter('currency', ...)`, local `filters: {}`) are used in templates as `{{ price | currency }}` and in `v-bind`. Search for `| name` in templates.
- **Vuex**: getters, mutations and actions are called by string (`commit('SET_USER')`, `dispatch('user/fetch')`, `mapGetters(['x'])`, `mapActions({ alias: 'module/x' })`, `this.$store.getters['module/x']`). Namespaced modules prefix the module path. Mutation-type constants are often in a separate file.
- **Pinia**: stores accessed via `storeToRefs`, `mapStores`, `mapState`/`mapActions` or `store[actionName]`.
- **Nuxt 2 component options**: `asyncData`, `fetch`, `head`, `middleware`, `layout`, `validate`, `watchQuery` and `transition` are called by the framework. The same applies to `nuxtServerInit` in the store.
- **Vue 2 component contracts**: `$listeners` and `$attrs` forwarding, `.native` event modifiers, `.sync` props (`update:propName` events), and the `model: { prop, event }` option, which renames the `v-model` contract.
- **Vue 2 reactivity**: `Vue.set`/`this.$set` and `Vue.delete` are required for reactivity on new object keys and array indexes. They are not redundant wrappers around assignment.
- **Class components** (`vue-class-component`, `vue-property-decorator`, `vue-facing-decorator`): `@Prop`, `@Watch`, `@Emit` and getters as computed properties are used by name through decorators.

## Idiomatic reductions

| Verbose | Idiomatic | Version | Watch out |
|---|---|---|---|
| `v-if="x" ... v-if="!x"` | `v-if` / `v-else` | both | |
| `:prop="true"` | `prop` | both | boolean props only |
| `@click="handle()"` | `@click="handle"` | both | `handle` will receive the event |
| `v-bind:x` / `v-on:x` | `:x` / `@x` | both | |
| `data` field or `ref` + `watch` that only copies a derived value | `computed` | both (`ref` 2.7+) | only if the field is never written elsewhere, and the `watch` uses `immediate: true` or the initial value already equals the derived one. A `watch` also runs asynchronously and honours `flush`, so code that reads the value in the same tick may see a different value |
| method called from the template with no arguments to derive state | `computed` | both | computed values are cached; keep a method if it reads non-reactive state such as `Date.now()` |
| `computed(() => props.x)` only to rename a prop | `props.x` in template / script | 2.7, 3 | keep if needed to preserve reactivity when destructuring |
| `defineProps` + `withDefaults` | reactive props destructure with defaults | 3.5+ | only if the project already uses the style |
| `:x="x"` | `:x` same-name shorthand | 3.4+ | |
| `prop` + `emit('update:modelValue')` pair | `defineModel()` | 3.4+ | only if the project already uses `defineModel`. Without a parent `v-model`, `defineModel` keeps local mutable state, while prop + emit stays fixed |
| `defineEmits` runtime declaration + separate TS types | type-only declaration | 2.7, 3.3+ | |
| `.sync` modifier + `update:x` event | keep | 2 | `v-model:x` does not exist in Vue 2 |
| `Vue.set(this.obj, 'k', v)` | `this.obj.k = v` | 2 | only when `k` is an object key (not an array index) that exists on every object ever assigned to `this.obj`, including objects replaced from API responses |
| the same logic duplicated across components | one shared helper in the style the components already use: a mixin or plain function for Options API components, a composable for Composition API components | both | composables require 2.7+ or `@vue/composition-api` |

## Vue-specific slop

- Wrapper components that only forward all props/slots to a single child (`v-bind="$attrs"`, plus `v-on="$listeners"` in Vue 2) with no added behavior.
- Composables that wrap a single `ref` with no logic, duplicated across features.
- Mixins that are used by only one component, or that contain only one trivial method. Inlining a mixin can change hook order and override precedence. Check both before inlining.
- Global filters duplicated as methods or utility functions with the same logic.
- Empty lifecycle hooks (`mounted() {}`, `onMounted(() => {})`), empty `data() { return {} }`, empty `<style scoped>` and empty `<script>` blocks.
- Duplicate Vuex or Pinia getters that recompute the same value under different names.
- Vuex mutations that only set a field and are wrapped by an action that only commits them. Keep both if the project's convention requires every mutation to go through an action.
- Unused CSS in `<style scoped>`: a selector that matches nothing in the component's template. Classes can be added dynamically through `:class` strings, and child components can be styled with `:deep()`, `::v-deep` or `/deep/` (Vue 2).
- Mixed Options and Composition API in the same component: report it, do not migrate it.
