# Rust reference

## Finding candidates

- `cargo build` / `cargo check --all-targets --all-features`: `dead_code`, `unused_*` warnings.
- `cargo clippy --all-targets --all-features -- -W clippy::all -W clippy::pedantic` (read-only listing). Useful lints: `needless_return`, `redundant_clone`, `needless_borrow`, `manual_map`, `question_mark`, `match_like_matches_macro`, `single_match`, `redundant_closure`, `unnecessary_unwrap`, `manual_let_else`, `derivable_impls`, `useless_conversion`, `needless_collect`.
- Search for `#[allow(dead_code)]`, `#[allow(unused)]`: AI-generated code often silences warnings instead of deleting dead code. Remove the attribute temporarily to see what is really dead.

## Dynamic-usage traps

- **`pub` items in a library crate** are public API; in a binary crate or `pub(crate)` they are not. Check `Cargo.toml` (`[lib]`, `[[bin]]`) and who depends on the crate in the workspace.
- **Trait implementations are used implicitly**: `Display`, `Debug`, `From`/`Into` (used by `?` and `.into()`), `Drop`, `Default`, `Deref`, `Iterator`, `FromStr` (`parse()`), `Serialize`/`Deserialize`, `PartialEq`/`Hash` (collections). No direct caller does not mean unused.
- **Derive macros and attributes**: `#[derive(...)]`, `#[serde(rename, default, skip)]` change serialized format — behavior. `#[repr(C)]`, `#[no_mangle]`, `extern "C"`, `#[wasm_bindgen]`, `#[tauri::command]`, `#[tokio::main]`, Axum/Actix handlers registered by function reference.
- **Conditional compilation**: `#[cfg(feature = "...")]`, `#[cfg(test)]`, `#[cfg(target_os = ...)]` — code that looks dead in the default build may compile under another feature/target. Check with `--all-features` and the CI matrix.
- `build.rs`, proc-macro crates, `macro_rules!` that generate code referencing items by name, `include!`/`include_str!`.
- `mod.rs` / `lib.rs` re-exports (`pub use`) define the public surface.

## Idiomatic reductions

| Verbose | Idiomatic | Watch out |
|---|---|---|
| `return x;` at end of fn | `x` | |
| `match r { Ok(v) => v, Err(e) => return Err(e.into()) }` | `r?` | `?` calls `From::from` — same conversion needed |
| `match opt { Some(x) => Some(f(x)), None => None }` | `opt.map(f)` | |
| `match opt { Some(x) => x, None => default }` | `opt.unwrap_or(default)` / `unwrap_or_else` | eager vs lazy evaluation of `default` |
| `match opt { Some(x) => x, None => return ... }` | `let Some(x) = opt else { return ... };` | Rust ≥ 1.65 |
| `match x { A => true, _ => false }` | `matches!(x, A)` | |
| `match` with one arm + `_ => {}` | `if let` | |
| `if x.is_some() { x.unwrap() }` | `if let Some(v) = x` | |
| Manual loop pushing into `Vec` | iterator chain + `collect()` | keep the loop if it has early return/side effects; readability guard |
| `.iter().map(...).collect::<Vec<_>>().len()` | `.count()` | `needless_collect` |
| `.clone()` on values used once afterwards | move / borrow | the compiler verifies — but `Rc`/`Arc` clones may be intentional for ownership |
| `&x.to_string()` / `String::from` passed where `&str` works | `&x` / `"..."` | |
| `.map_err(\|e\| MyErr::from(e))?` | `?` with existing `From` impl | |
| Manual `impl Default` equal to field defaults | `#[derive(Default)]` | only if every field's default matches |
| Manual `impl Debug/PartialEq/Clone` that is field-by-field | `#[derive(...)]` | `Debug` output format may change — check if it is logged/asserted |
| `x.len() == 0` | `x.is_empty()` | |
| `Box<dyn Trait>` with a single implementation | concrete type / generic | trait objects used for test doubles or plugins — keep |

## Rust-specific slop

- Error enums with many variants that are never constructed, or duplicated per module with the same meaning (check `thiserror` messages — they are behavior).
- Builders for structs with 2–3 fields, used once.
- Traits with a single implementation and no generic consumers.
- `unwrap()` replaced by verbose `match` + `panic!` with the same message — simplify only if the panic message is unchanged.
- `#[allow(...)]` attributes silencing unused warnings on code that is actually dead.
- `async` functions with no `.await` inside (changes the signature to return a future — callers must be updated; medium risk).
- Getter/setter methods for plain fields inside the same module.
- Do not touch `unsafe` blocks as part of the purge unless trivially dead — report them instead (high risk).
