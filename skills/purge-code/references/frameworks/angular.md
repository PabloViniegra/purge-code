# Angular reference

Read `../javascript-typescript.md` first.

## Finding candidates

- `ng build` (AOT compile catches template references), `ng lint` (angular-eslint), `tsc --noEmit -p tsconfig.app.json`.
- angular-eslint rules: `no-empty-lifecycle-method`, `use-lifecycle-interface`, `prefer-standalone`, `no-input-rename`.

## Dynamic-usage traps

- **Templates** (`.html` or inline `template:`) reference component members, pipes and directives by name. A method with no TS caller may be bound in the template — search the template file.
- **Selectors**: components/directives are used as `<app-foo>`, `[appFoo]` attributes in other templates, not via imports.
- **Pipes** used by name (`| myPipe`), registered in `imports` (standalone) or `NgModule.declarations`.
- **Dependency injection**: services are resolved by class token or `InjectionToken`; `providedIn: 'root'` services may have no import beyond the injecting constructor/`inject()` call. Providers in `app.config.ts`, `providers:` arrays, `APP_INITIALIZER`, `HTTP_INTERCEPTORS`/functional interceptors, `multi: true` tokens.
- **Routing**: `loadComponent`/`loadChildren` lazy imports, guards and resolvers referenced in route configs, route `data`.
- **Lifecycle hooks** (`ngOnInit`, `ngOnChanges`, `ngOnDestroy`, `ngAfterViewInit`…) are called by the framework — never "unused", but empty ones are removable.
- `@Input()`/`input()`, `@Output()`/`output()`, `model()` used by parent templates; `@HostListener`, `@HostBinding`, `host:` metadata; `@ViewChild` queries.
- Angular Elements, `ComponentFactory`/`ViewContainerRef.createComponent` with dynamic types.

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `ngOnInit() {}` + `implements OnInit` | remove both | only if empty |
| `constructor() {}` empty | remove | |
| Manual `subscribe` + `unsubscribe` in `ngOnDestroy` | `async` pipe or `takeUntilDestroyed()` | subscription timing and multicasting change — medium risk |
| `Subject` + `ngOnDestroy` `destroy$` boilerplate duplicated | `takeUntilDestroyed()` (v16+) / `DestroyRef` | check version |
| `*ngIf` / `*ngFor` with `CommonModule` (v17+) | `@if` / `@for` built-in control flow | `@for` requires `track`; apply only if the project already uses control flow — no project-wide migration |
| `BehaviorSubject` used only as a synchronous value holder | `signal()` | only if the project uses signals and no consumer relies on the observable |
| `computed`-like getters recalculated in templates | `computed()` signal | |
| `@Input() set x(v) { this._x = v }` + `get x()` with no logic | plain input | |
| `.pipe(map(x => x))`, `.pipe()` empty | remove operator | |
| `of(x).pipe(...).subscribe()` for synchronous work | plain code | ordering of side effects |
| NgModule that only declares and exports one standalone-capable component | standalone import | only if the project is already standalone |

## Angular-specific slop

- Services that only wrap `HttpClient` calls one-to-one without mapping, error handling or caching, duplicated per feature — merge into one, keep the public method names consumers use.
- Shared modules re-exporting everything "just in case": remove only exports no template uses (AOT build will fail otherwise — good signal).
- Duplicate interfaces/models for the same API payload per feature.
- `implements OnDestroy` with an empty `ngOnDestroy`.
- `ChangeDetectorRef.detectChanges()` sprinkled defensively — removing can change rendering; high risk, report only.
- Generated `.spec.ts` with only `should create` — tests are out of scope: keep.
