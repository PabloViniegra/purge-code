# purge-code

An agent skill for finding dead code, duplication and unnecessary abstractions in JavaScript, TypeScript, Python, Go and Rust projects. It checks dynamic references, proposes batches for approval, and verifies changes with the project's own checks.

## Install

```sh
npx skills add PabloViniegra/purge-code --skill purge-code
```

From a local checkout, run `npx skills add . --list` to preview discovery. The bundled check detector and line counter use Python 3 (3.11+ recommended) and the standard library.

## Example

> Use purge-code to review the API package for dead code. Show me the evidence for each candidate and wait for approval before editing.

The final report includes approximate line-count changes, verification results and candidates skipped because their use could not be ruled out.
