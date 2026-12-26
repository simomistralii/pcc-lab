# Use pcc in your CI

The repository ships a composite GitHub Action. It installs `pcc-lab` from PyPI,
runs `pcc verify` over the files you name, and fails the job if any program has a
claim that does not go through. It also fails if the paths you gave match
nothing, because a CI step that silently verifies zero files is worse than none.

## A worked example

A repository with `.pcc` programs under `proofs/` needs one workflow:

```yaml
name: proofs

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: simomistralii/pcc-lab@v0.2.0
        id: pcc
        with:
          paths: proofs/*.pcc
      - name: Report the claim count
        run: echo "verified ${{ steps.pcc.outputs.claims }} claims"
```

If `proofs/gcd.pcc` contains a claim the verifier cannot discharge, that step
prints the failing claim and the job goes red, with an annotation pointing at the
file. Nothing is uploaded anywhere; verification happens on the runner.

## Inputs

| input | default | meaning |
| --- | --- | --- |
| `paths` | `examples/*.pcc` | space separated files or globs to verify |
| `version` | `0.2.0` | `pcc-lab` version from PyPI, or `local` to install the checked out repository |
| `python-version` | `3.12` | interpreter for the action |
| `extra-args` | empty | extra arguments for `pcc verify` |

## Output

| output | meaning |
| --- | --- |
| `claims` | total claims verified across every file |

## What it does not do

- It does not run `pcc check` on a stored certificate. If you want the second,
  independent check in CI, add a step that runs `pcc check` yourself; the action
  keeps one job: proving. Use `pcc check source.pcc certificate.json --quiet`
  to suppress the success message while keeping failure reports and exit codes.
  If you also pass `--json`, the JSON report takes precedence.
- It does not cache the install, publish certificates, or run the toy machine.
- It is not on the GitHub Marketplace yet. Marketplace listing is free, but the
  switch lives in the web release form and needs the account owner to accept the
  Marketplace Developer Agreement once, so until that happens you reference the
  action by tag as in the example above.

The action is tested by `.github/workflows/action-selftest.yml`, which runs it
twice on every push: once on programs that verify, and once on
`examples/invalid/out_of_bounds.pcc`, where the job must fail. The second run is
the one that matters; an action that cannot fail is decoration.
