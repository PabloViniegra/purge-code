# Python reference (Flask, Django, FastAPI)

## Finding candidates

- `ruff check --select F401,F841,F811,ARG,SIM,RET,PIE,UP,C4 --no-fix` (read-only listing; works without changing config if ruff is installed).
- `vulture` if installed (high false-positive rate — treat results as candidates only).
- `mypy`/`pyright` with existing config to confirm types before removing defensive checks.

## Dynamic-usage traps

- Flask: view functions are registered by decorator and referenced by `url_for("endpoint")` strings and in Jinja templates. Search template folders.
- Django: apps listed in `INSTALLED_APPS`, models referenced as `"app.Model"` strings (`ForeignKey`, `apps.get_model`, settings such as `AUTH_USER_MODEL`), URL names used by `reverse()` and `{% url %}`, management commands, template tags and filters, `admin.py`, `apps.py` `ready()` and signal receivers found by module path, middleware and context processors listed in settings, model fields used by migrations, serializers and templates.
- FastAPI: route functions registered by decorator, dependencies used only through `Depends(...)`, Pydantic model fields that define the request/response schema, `lifespan`/startup handlers, exception handlers.
- Blueprints, `app.register_blueprint`, CLI commands (`@app.cli.command`), `before_request`/`errorhandler` hooks, Celery tasks referenced by name.
- `getattr(obj, name)`, `importlib.import_module`, entry points in `pyproject.toml`/`setup.cfg`, plugin registries, `__all__`.
- `__init__.py` re-exports are public API for packages.
- SQLAlchemy models/columns referenced by migrations, relationships declared as strings, Marshmallow/Pydantic fields consumed by clients.
- Pytest fixtures are used by parameter name — never "unused".
- Dunder methods (`__eq__`, `__hash__`, `__repr__`, `__enter__`) are called implicitly.

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `r = []` + `for` + `append` | list comprehension | keep loop if body has side effects or `break` |
| `if x in d: v = d[x] else: v = default` | `d.get(x, default)` | `defaultdict` behavior differs |
| `if len(seq) == 0` / `if seq == []` | `if not seq` | `None` vs empty may matter |
| `if cond: return True` / `return False` | `return cond` | wrap in `bool()` if callers need a real bool |
| `for i in range(len(xs)): x = xs[i]` | `for i, x in enumerate(xs)` | |
| `f = open(...); ...; f.close()` | `with open(...)` | |
| `"%s" % x` / `.format()` | f-string | keep `%` in `logging` calls (lazy formatting) |
| `x = a if a else b` | `x = a or b` | identical truthiness, fine |
| manual `__init__` assigning fields only | `@dataclass` | changes `__eq__`/`__repr__` — behavior! only if not compared/printed, or ask |
| `dict(zip(keys, values))` helper functions | inline | |
| `try: x = d[k] except KeyError: x = None` | `d.get(k)` | |
| `isinstance(x, A) or isinstance(x, B)` | `isinstance(x, (A, B))` | |
| `lambda x: f(x)` | `f` | |
| nested `if a: if b:` | `if a and b:` | |
| `Optional[X]`, `List[X]` (py ≥ 3.10 project) | `X \| None`, `list[X]` | only if the project's minimum Python supports it |

## Slop specific to Python

- Classes with only `@staticmethod`s → module-level functions (keep if referenced as a namespace in many call sites and the change is large).
- `try/except Exception as e: raise e` or `except: pass` around code that cannot fail.
  *Trap:* `except Exception: logger.exception(...)` is behavior.
- Getter/setter methods for plain attributes; `@property` that returns `self._x` with no logic and no setter control.
- Docstrings like `"""Get user.\n\nArgs:\n    user_id: The user id.\n\nReturns:\n    The user."""`.
- Type hints repeated in docstrings.
- `if __name__ == "__main__":` blocks in library modules that only run demo code.
- Reimplementations of `itertools`, `functools`, `pathlib`, `collections` utilities.
