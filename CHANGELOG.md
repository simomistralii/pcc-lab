# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Presentation, hygiene and type safety. No change to the language, the
certificate format or what the checker accepts.

- A new README front page: an animated banner (`docs/assets/banner.svg`), an
  at-a-glance table, and a Mermaid diagram of the verify and check pipeline that
  marks which stage is trusted and which is not.
- The package now type checks cleanly with `mypy` (22 errors fixed, mostly
  `object` annotations that should have been `int` or `Fraction`), and CI runs
  it on every push.
- The version lives in one place, `src/pcc/_version.py`; certificates now record
  it by default instead of a second hard-coded copy. Three tests pin this down.
- CI cancels superseded runs, caches pip and runs with read-only permissions.
- Issue and pull request templates, Dependabot for the workflow actions, and a
  `CITATION.cff` so GitHub shows how to cite the repository.
- The committed `.coverage` data file is removed and ignored.

## [0.2.0] - 2026-12-20

Two things that let other people use the lab, and nothing about the language.

- A composite GitHub Action, `action.yml`, that installs `pcc-lab` and runs
  `pcc verify` over the paths you name, failing the job on any claim that does
  not go through and on any glob that matches nothing. `docs/github-action.md`
  has a worked example workflow; `.github/workflows/action-selftest.yml` runs the
  action twice on every push, including once on a program it must reject.
- Editor support: a TextMate grammar for `.pcc` (comments, keywords, contract
  clauses, types, numbers, calls) plus a VS Code manifest and language
  configuration, in `editors/`. `editors/README.md` says how to install it and
  what it does not do.
- Specs for both, written before the code: `docs/specs/github-action.md` and
  `docs/specs/editor-support.md`.
- 240 tests, including new checks that the action's manifest matches the package
  version, that the summary line the action parses still parses, that a broken
  program still exits non-zero, and that every keyword in the lexer appears in
  the grammar.

## [0.1.0] - 2026-12-19

First release.

- Language: `fn` with `requires`/`ensures` contracts, `int`, `bool`,
  `int[N]` arrays, `if`/`else`, `while` with `invariant` and `variant`,
  `assert`, `print`, `return`, calls between functions (recursion rejected).
- Verifier: symbolic execution with versioned variables, one claim per
  obligation, Farkas certificates found by Fourier-Motzkin elimination.
- Checker: independent module that regenerates claims from the source and
  verifies every proof with exact rational arithmetic. It does not import the
  verifier or the proof search.
- Compiler and toy stack machine with optional bounds and division checks.
- CLI: `verify`, `check`, `run`, `compile`, `explain`.
- Six examples that verify, seven that are rejected on purpose, 229 tests.
