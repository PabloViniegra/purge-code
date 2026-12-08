# purge-code

An agent skill for finding dead code, duplication and unnecessary abstractions in JavaScript, TypeScript (including Vue 2 and Vue 3), Python, Go, Rust and Java projects. It checks dynamic references, proposes batches for approval, and verifies changes with the project's own checks.

## Install

```sh
npx skills add PabloViniegra/purge-code
```

From a local checkout, run `npx skills add . --list` to preview discovery. The bundled check detector and line counter use Python 3 (3.11+ recommended) and the standard library. Their tests run with `python3 -m unittest discover -s skills/purge-code/tests`.

## Usage

Open the project in your coding agent and name the package or directory you want reviewed. For example:

> Use purge-code to review the API package for dead code. Show me the evidence for each candidate and wait for approval before editing.

## What to expect

1. The agent runs the project's available checks to establish a baseline and records an approximate line count.
2. It looks for references in source files, templates, configuration and framework entry points. For example, a Next.js route can receive requests even when nothing imports it.
3. You review the evidence, affected files and risk for each proposed batch. You can approve a subset or stop after the audit.
4. The agent reruns the checks after each approved batch. If a batch introduces a failure, it undoes that batch before trying a smaller change or skipping it.

The final report shows the line-count change per language, which checks passed, and why any candidates were skipped or reverted.
