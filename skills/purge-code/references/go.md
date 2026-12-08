# Go reference

## Finding candidates

- `go vet ./...` and the compiler (unused imports/locals are already errors).
- `staticcheck ./...` if installed: `U1000` (unused), `S1*` (simplifications), `SA4*`.
- `deadcode ./...` (golang.org/x/tools) if installed — reports functions unreachable from `main`.
- `golangci-lint run` with existing config (`unused`, `gosimple`, `unparam`, `dupl`).

## Dynamic-usage traps

- Exported identifiers (capitalized) may be used by other modules. In a `main` module or `internal/` package, exported does not mean public — check `go.mod` and who imports the package.
- Interface satisfaction is implicit: a method with no direct callers may exist to satisfy an interface (`String()`, `Error()`, `MarshalJSON`, `ServeHTTP`, `Scan`/`Value`).
- Reflection: struct tags (`json`, `db`, `yaml`), fields accessed by encoding packages, template field names (`{{.Field}}`).
- `init()` functions and blank imports (`_ "pkg"`) are registration side effects.
- Build tags / `//go:build` and `_test.go`, `//go:generate`, `//go:embed`, `//go:linkname`.
- Compile-time interface checks `var _ I = (*T)(nil)` are intentional — keep.

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `if err != nil { return err }; return nil` | `return err` | only when nothing else runs in between |
| `if x { return true }; return false` | `return x` | |
| `else` after `return` | drop `else`, outdent | |
| `for i := 0; i < len(s); i++ { v := s[i] }` | `for _, v := range s` | range copies values; pointer semantics |
| `for i := 0; i < n; i++` (Go ≥ 1.22) | `for i := range n` | check `go` directive in `go.mod` |
| hand-written `contains`, `index`, `max`, `min`, `sort` helpers | `slices.Contains`, `slices.Index`, built-in `min`/`max` (1.21), `slices.Sort` | check `go` version |
| hand-written map keys/clone helpers | `maps.Keys`, `maps.Clone` | `maps.Keys` returns an iterator in 1.23+ |
| `var x T = T{}` | `var x T` or `x := T{}` | |
| `x := make([]T, 0)` then append | `var x []T` | nil vs empty slice differs in JSON (`null` vs `[]`)! |
| `strings.Index(s, x) != -1` | `strings.Contains(s, x)` | |
| `fmt.Sprintf("%s", s)` | `s` | |
| `errors.New(fmt.Sprintf(...))` | `fmt.Errorf(...)` | |
| `s[a:len(s)]` | `s[a:]` | |

## Slop specific to Go

- Interfaces declared next to their only implementation, consumed by nobody else → use the concrete type (Go idiom: define interfaces at the consumer).
  *Trap:* keep if tests use a fake implementation.
- Constructors `NewX()` that return `&X{}` with no setup, used once.
- Getters on unexported fields in the same package.
- Error wrapping that adds no context (`fmt.Errorf("%w", err)`).
  *Trap:* changing wrapping changes `errors.Is`/`errors.As` and messages — only remove when the message and chain are unchanged.
- Duplicated error variables / sentinel errors with the same meaning.
- Manual mutex-wrapped maps re-implemented in several packages.
- Comments like `// GetUser gets the user` — golint convention requires a doc comment starting with the name on exported identifiers; shorten to something useful but do not delete if lint enforces it.
