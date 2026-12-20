# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

End-to-end tests, and the bugs they found. No change to the language or the
certificate format; the checker now accepts less.

- **Fixed a soundness hole in the checker.** A claim with an arithmetic goal
  (bounds, divzero, requires, ensures, invariant, variant, assert) was accepted
  if its proof said `{"rule": "replay", "verdict": "pass"}`, so a forged
  certificate made only of replay entries was accepted for a program the
  verifier rejects, such as `examples/invalid/out_of_bounds.pcc`. Only claims
  without a goal (`type`, `init`, `termination`) may be replayed now.
- The checker rejects, instead of crashing on, claim ids and kinds that are not
  strings and premises that are not a list of strings; it refuses multipliers
  not written `p` or `p/q` (an exponent such as `1e999999999` used to hang it)
  and a `certificate_version` of `true`.
- `pcc verify` and `pcc compile` report an output path that cannot be written as
  an input error (exit 2) instead of a traceback; every command does the same for
  a source or certificate that is not UTF-8 text.
- `pcc run --entry` on a function with parameters but no `--args` is refused
  instead of running it on zeros, and `--max-steps` must be a positive integer.
- The GitHub Action names each glob that matches nothing with its own
  `::error::no files matched` annotation, and its self-test now runs a third job
  on a glob that matches nothing.
- `tests/test_e2e.py`, 95 tests: the whole pipeline as a separate process, the
  README and walkthrough output checked against the tool, the tamper script, the
  action's verify step run as the action runs it, forged and malformed
  certificates through `pcc check`, and bad input on every command.

Presentation, hygiene and type safety, earlier in this release cycle. No change
to the language or the certificate format.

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
