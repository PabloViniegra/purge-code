# Node.js backends: Express, NestJS, Fastify (and Hono/Koa)

Read `../javascript-typescript.md` first.

## Finding candidates

- `tsc --noEmit`, ESLint, `knip`; NestJS: `nest build`.
- Map every route: list `app.get/post/...`, `router.*`, `@Controller`/`@Get`, `fastify.route`/`register` calls before judging handlers as unused.

## Dynamic-usage traps

- **Express**: middleware registered with `app.use` (possibly in loops or from arrays); routers mounted by path; **error handlers are identified by arity** — `(err, req, res, next)` must keep all four parameters even if `next` is unused.
- **NestJS**: everything is wired by decorators and DI. Providers are resolved by class token or string/symbol tokens (`@Inject('TOKEN')`); classes listed in `providers`, `controllers`, `imports`, `exports` of a `@Module` are used even without direct references. Guards, interceptors, pipes and filters may be global (`app.useGlobal*`, `APP_GUARD`). Event handlers (`@OnEvent('name')`), cron jobs (`@Cron`), message patterns (`@MessagePattern`) are called by name.
- **NestJS DTOs**: `class-validator` / `class-transformer` decorators are runtime validation and serialization — removing a decorator or field changes behavior. Swagger decorators shape the public API docs.
- **Fastify**: plugins via `register`, decorators (`fastify.decorate`), hooks; **JSON schemas drive validation and response serialization** — removing a property from a response schema removes it from the output.
- ORM entities/models (Prisma schema, TypeORM entities, Mongoose schemas, Drizzle tables) are referenced by migrations and by name.
- Queue/job processors and webhooks registered by string name; env-driven feature toggles.

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `try { ... } catch (e) { next(e) }` in every Express 5 async handler | let it throw | Express 5 forwards rejected promises; Express 4 does **not** |
| Per-route `res.status(500).json(...)` catch blocks | central error middleware already present | only if the response body/status stays identical |
| Duplicated input validation per handler | existing validation layer (zod schema, Nest `ValidationPipe`, Fastify schema) | do not add a new library |
| `router.get('/a', h); router.post('/a', h2)` | `router.route('/a').get(h).post(h2)` | only if shorter overall |
| `async` handler with no `await` | plain function | Express 4 error handling changes for sync throws vs rejections — check |
| NestJS service method that only calls the repository 1:1 | call the repository from the controller | **only** if the project has no layering convention; otherwise skip (architecture is not slop) |
| `@Injectable()` service with no state and one function used once | inline | DI tokens used in tests for mocking — check |
| Manual `res.json(await service.x())` in Nest controllers | `return service.x()` | interceptors and status codes must stay the same |

## Backend-specific slop

- Repository + service + manager + helper layers that each forward the same call.
- Duplicated DTOs/types for request, response and entity with identical fields — merge only private types; public DTOs are API.
- Logging the same error at every layer (`logger.error` then rethrow, repeated 3×) — report only. Removing a log entry changes observable output.
- Config loaders reading the same env var in several modules.
- Health-check, CORS or body-parser middleware registered twice.
