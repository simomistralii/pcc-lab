# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.0] - 2026-12-26

A machine-readable result for `pcc run`, contributed from outside. No change to
the language, the certificate format or the trusted base.

- **`pcc run --json` writes one object to stdout**: `{"value": ..., "steps": ...,
  "output": [...]}`, where `output` holds the lines the program printed. A
  program that prints and then traps yields only `{"error": "..."}` and exit 1,
  so a script never has to pick the JSON out of the program's own output. Without
  the flag nothing changes: output streams as it runs and the summary line is
  printed as before. Contributed by
  [@zakehowell](https://github.com/zakehowell) in
  [#12](https://github.com/simomistralii/pcc-lab/pull/12) against issue #4, with
  two regression tests that fail on 0.3.0 and pass here.
- Usage errors still go to stderr as text with exit 2 under `--json`, because
  they fail before anything runs: exit 2 means it never ran, exit 1 with a JSON
  object means it ran and trapped.

## [0.3.0] - 2026-12-26

A CI affordance for `pcc check`, contributed from outside. No change to the
language, the certificate format or the trusted base.

- **`pcc check --quiet` prints nothing when a certificate is accepted**, and
  still prints the whole rejection report and exits 1 when it is not, so a green
  CI step stays quiet while a red one still says why. With `--json` the JSON
  report wins, since a machine is reading. Contributed by
  [@senarais](https://github.com/senarais) in
  [#13](https://github.com/simomistralii/pcc-lab/pull/13) against issue #3: four
  regression tests that fail on 0.2.1 and pass here, and the flag is documented
  in `docs/github-action.md`.
- The repository now publishes itself: `.github/workflows/release.yml` builds,
  checks the tag, `pyproject.toml`, `pcc.__version__` and the first CHANGELOG
  heading agree, and uploads to PyPI when a release is published.

## [0.2.1] - 2026-12-21

A soundness fix, and the tests that found it. No change to the language or the
certificate format.

- **The checker no longer accepts a replay proof for an arithmetic claim.** Before
  this, a certificate whose claims all carried `{"rule": "replay", "verdict":
  "pass"}` was accepted for any program the checker could regenerate claims for,
  including programs the verifier rejects. On 0.2.0, a forged certificate for
  `examples/invalid/out_of_bounds.pcc` verified; on this version it is refused
  with "an arithmetic claim needs a Farkas proof, not a replay". This is the one
  failure mode `IMPACT.md` says matters, and it was found by a new end-to-end
  test suite rather than by review.
- Multipliers are parsed against a strict `p` or `p/q` pattern with a length
  limit, so an exponent such as `1e999999999` is refused before `Fraction` is
  asked to expand it.
- The checker rejects, instead of crashing on, claim ids and kinds that are not
  strings, premises that are not a list of strings, and a `certificate_version`
  of `true`.
- Malformed certificates no longer crash or hang; unwritable and non-UTF-8 files
  produce diagnostics instead of tracebacks; `pcc run` no longer runs a function
  on zeros when `--args` is missing; the GitHub Action says clearly when a glob
  matches nothing.
- `tests/test_e2e.py` runs the workflows a user runs, as separate processes,
  including the action's verify step, forged and malformed certificates, and the
  README's own output.
- Presentation, hygiene and type safety, earlier in this release cycle: a README
  front page with a banner (`docs/assets/banner.svg`), an at-a-glance table and a
  Mermaid diagram of the verify and check pipeline that marks which stage is
  trusted and which is not; the package type checks cleanly with `mypy` (22
  errors fixed) and CI runs it on every push; the version lives in one place,
  `src/pcc/_version.py`, and certificates record it by default instead of a
  second hard-coded copy, pinned by three tests; CI cancels superseded runs,
  caches pip and runs with read-only permissions; issue and pull request
  templates, Dependabot for the workflow actions, and a `CITATION.cff`; the
  committed `.coverage` data file is removed and ignored.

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
