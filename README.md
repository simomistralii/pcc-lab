# pcc-lab

**Proof-carrying code in miniature: a tiny language, a verifier that writes every claim down as a JSON certificate, and a checker small enough to read in one sitting that verifies the certificate without trusting the verifier.**

<div align="center">

<img src="https://raw.githubusercontent.com/simomistralii/pcc-lab/main/docs/assets/banner.svg" alt="pcc-lab: a program goes into the verifier, which writes a certificate that a small independent checker accepts" width="100%">

[![tests](https://github.com/simomistralii/pcc-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/simomistralii/pcc-lab/actions/workflows/ci.yml)
[![action self-test](https://github.com/simomistralii/pcc-lab/actions/workflows/action-selftest.yml/badge.svg)](https://github.com/simomistralii/pcc-lab/actions/workflows/action-selftest.yml)
[![pypi](https://img.shields.io/pypi/v/pcc-lab?color=7c3aed)](https://pypi.org/project/pcc-lab/)
[![python](https://img.shields.io/pypi/pyversions/pcc-lab?color=0891b2)](https://pypi.org/project/pcc-lab/)
[![licence](https://img.shields.io/pypi/l/pcc-lab?color=334155)](LICENSE)
<br>
[![coverage](https://img.shields.io/badge/coverage-93%25-brightgreen)](IMPACT.md#numbers)
[![typed](https://img.shields.io/badge/types-mypy%20clean-2a6db2)](pyproject.toml)
[![lint](https://img.shields.io/badge/lint-ruff-d7ff64?labelColor=261230)](https://github.com/astral-sh/ruff)
[![dependencies](https://img.shields.io/badge/runtime%20dependencies-0-success)](pyproject.toml)
[![checker](https://img.shields.io/badge/checker-167%20lines-22d3ee)](src/pcc/checker.py)

[Try it](#try-it) · [How it works](#how-it-works) · [What it proves](#what-it-proves) · [What it does not prove](#what-it-does-not-prove) · [Compare](#how-it-compares) · [CI action](#use-it-in-your-ci) · [Docs](docs/walkthrough.md)

</div>

---

![pcc verify, then a tampered certificate rejected by the checker](https://raw.githubusercontent.com/simomistralii/pcc-lab/main/docs/demo.gif)

## At a glance

| | |
| --- | --- |
| **Input** | a program in a small imperative language with `requires`, `ensures`, `invariant` and `variant` clauses |
| **Output** | a JSON certificate: one claim per safety obligation, each with a Farkas proof made of exact rational multipliers |
| **Root of trust** | `pcc check`: the checker in `src/pcc/checker.py` (167 lines) and the arithmetic in `src/pcc/linear.py`. It re-derives each listed claim and shares the claim generator with the verifier, so it checks that every listed obligation is discharged, not which obligations a program has |
| **Not trusted** | the proof search; its output is re-checked, never believed |
| **Footprint** | about 3,400 lines of Python, standard library only, 341 tests, 93% coverage |

## Try it

```console
$ pip install pcc-lab
$ pcc verify examples/walkthrough.pcc
verified 14 claims in 6 ms; certificate written to examples/walkthrough.pcc.cert.json
  bounds               2
  init                 2
  invariant-entry      2
  invariant-preserved  2
  requires             2
  termination          1
  type                 1
  variant-decrease     1
  variant-nonneg       1
$ pcc check examples/walkthrough.pcc examples/walkthrough.pcc.cert.json
certificate accepted: 14 claim(s) verified
```

Change one number in the certificate and the checker refuses it, because it re-derives every claim from the source and re-checks every proof itself:

```console
$ bash examples/tamper.sh examples/walkthrough.pcc
verified walkthrough.pcc, certificate written
tampered with fill#2: one multiplier 1 -> 2
certificate rejected: 1 problem(s)
  fill#2: the combination still contains variables: i@0
```

## The program behind that output

`examples/walkthrough.pcc`:

```
fn fill(n: int) -> int
  requires n >= 0
  requires n <= 4
{
  var a: int[4];
  var i: int = 0;
  while (i < n)
    invariant 0 <= i && i <= n
    variant n - i
  {
    a[i] = i * 2;
    i = i + 1;
  }
  return i;
}

fn main() -> int {
  return fill(4);
}
```

Fourteen claims come out of twenty lines. The two that matter for safety are `i@1 >= 0` and `i@1 <= 3`, the bounds of `a[i]`. The second one is proved by adding up three inequalities; `docs/certificates.md` does that sum by hand, and the checker does it with exact fractions. Read the versioned names as: `n@0` is the parameter as it arrived, `i@1` is `i` at the head of the loop, `i@2` is `i` after one turn of the body.

## How it works

```mermaid
flowchart LR
    src["source.pcc"]

    subgraph verify["pcc verify"]
        direction LR
        front["lexer, parser,<br>type checker"] --> gen["claim generator<br>(vcgen)"] --> search["proof search<br>(Fourier–Motzkin)"]
    end

    cert[(".cert.json<br>claims + Farkas multipliers")]

    subgraph check["pcc check: the root of trust"]
        direction LR
        refront["re-parse and<br>re-type-check"] --> regen["re-generate<br>every claim"] --> farkas["re-check each proof<br>with exact fractions"]
    end

    src --> front
    search --> cert
    src --> refront
    cert --> farkas
    farkas --> verdict{{"accepted / rejected"}}

    classDef untrusted fill:#3b0764,stroke:#c084fc,color:#f5f3ff
    classDef trusted fill:#052e1f,stroke:#34d399,color:#ecfdf5
    class search untrusted
    class farkas trusted
```

1. **Generate.** Symbolic execution with versioned variables turns every array access, division, call, loop and `assert` into a claim: a linear goal over the program's variables, with the facts that hold at that point as premises. Type and initialisation claims are checked by replaying those passes instead.
2. **Search.** Fourier–Motzkin elimination looks for non-negative multipliers that combine the premises and the negated goal into a contradiction: no variables left and a constant `c < 0` that would have to satisfy `c >= 0`. This is the clever part, and it is the part nobody has to trust.
3. **Write down.** Every claim and its multipliers go into the certificate, together with a SHA-256 of the source text.
4. **Check.** `pcc check` hashes the source, regenerates the claims itself, ignores the certificate's summary and claim order, and verifies each combination with `fractions.Fraction`: every multiplier non-negative, every variable cancelled, a strictly negative constant left over. The checker never imports the prover.

The checker reuses the same parser, type checker and claim generator as the verifier, so those stay in the trusted base. `docs/trusted-base.md` says exactly what that means and what it would take to remove it.

## What it proves

Every claim in a certificate is one of these:

- **bounds**: every array read and write has an index proven to be in `[0, length)`.
- **divzero**: every divisor is proven non-zero.
- **init**: every scalar is assigned before it is read (checked by replay).
- **type**: the program parses and type checks (checked by replay).
- **assert**: every `assert` the program contains.
- **invariant-entry**, **invariant-preserved**: the loop invariant holds on entry and is preserved by the body.
- **variant-nonneg**, **variant-decrease**: the loop variant is non-negative and strictly decreases, so the loop terminates.
- **requires**, **ensures**: every call satisfies the callee's precondition, and every return satisfies the caller's postcondition.
- **termination**: every loop declares an invariant and a variant, and the call graph is acyclic, so the whole program terminates.

## What it does not prove

This is the important section.

- **Not functional correctness.** Nothing here proves that `fill` returns the number you meant. A certificate says the program is memory safe, does not divide by zero, and terminates. It says nothing about whether the answer is right.
- **No theory of arrays.** Reading `a[i]` yields an opaque value. Facts about array contents cannot be proven, and array reads are rejected outright inside invariants and variants.
- **No integer division in the logic.** `a / b` is checked for `b != 0`, but the quotient is treated as an unknown value. `%` likewise.
- **Linear arithmetic only.** Multiplying two variables leaves the fragment and the verifier says so instead of guessing.
- **The compiler is trusted.** The certificate is about the source program. The compiler from source to bytecode is not verified, so a bug there would not be caught.
- **No model of a real machine.** The toy machine has unbounded integers and fixed-size arrays. There is no overflow, no stack, no heap, no operating system.
- **The verifier is not complete.** Some true claims cannot be proven by Farkas reasoning over the rationals. The verifier then reports the claim as unproven. It never reports a false claim as proven.

`docs/trusted-base.md` lists every step, whether it is trusted, and what it would take to stop trusting it.

## How it compares

Four tools that do this for real, and this one. Every claim in the table is taken from the tool's own documentation, linked underneath; where a comparison would be unfair, it is not scored.

| | What it is | What it proves | How a proof is checked | Trusted base includes |
| --- | --- | --- | --- | --- |
| [Rattle](https://github.com/anthropics/rattle) | Rust-like dependently typed language, published December 2026 as a research preview | memory safety up to functional correctness, down to x86-64 Linux executables | AnTT, its own dependent type theory and proof assistant | the compiler frontend, the AnTT kernel, and the match between its x86/Linux model and real hardware |
| [Dafny](https://dafny.org/) | verification-aware programming language, compiles to C#, Go, Python, Java and JavaScript | functional correctness against specifications | an SMT solver; the Z3 executable ships with Dafny | the verifier, the SMT solver, and the translation into it |
| [Why3](https://www.why3.org/) | platform for deductive verification, with its own language WhyML | functional correctness; extracts correct-by-construction OCaml | external automated and interactive theorem provers | those external provers |
| [Frama-C](https://frama-c.com/fc-plugins/wp.html) (WP plugin) | analysis platform for C | that ACSL contracts hold for all executions of the C code | weakest-precondition conditions discharged by external provers and proof assistants (Alt-Ergo, Coq, Z3, CVC4, anything Why3 supports) | the provers, and the model of C |
| **pcc-lab** | a teaching language in about 3,400 lines of Python | safety and termination, not functional correctness | Farkas certificates re-checked by a 167-line checker with exact fractions | the parser, the type checker, the claim generator, the compiler, and the toy machine |

Every tool in that table proves more than this one, and each has been used on real programs. The one axis where this lab is different is that the artifact carries a proof a third party can re-check with no solver in the loop, and the checker fits on a screen. That is a teaching property, not a research result. None of those tools is trying to be small, and this one is not trying to be useful on real code.

Sources, read on 19 December 2026: the [Rattle repository](https://github.com/anthropics/rattle) (its README and threat model), [dafny.org](https://dafny.org/) and the [Dafny installation page](https://dafny.org/dafny/Installation) (the bundled Z3), [why3.org](https://www.why3.org/) (external provers, OCaml extraction), and the [Frama-C WP plugin page](https://frama-c.com/fc-plugins/wp.html). `docs/rattle-comparison.md` has the longer Rattle comparison, including what this lab would need to become more like it.

## The worked example

`docs/walkthrough.md` takes `examples/walkthrough.pcc` from source to certificate to checked result, with the real output of every command and a hand-checked proof for one claim. It is the fastest way to see what a certificate actually is. `docs/language.md` is the grammar and the restrictions; `docs/certificates.md` is the format and the Farkas rule.

For scripts, `pcc run examples/sum.pcc --json` writes one object to stdout:

```json
{"value": 10, "steps": 100, "output": ["10"]}
```

`output` contains the lines printed by the program. On a runtime trap, the command
writes only `{"error": "..."}` and exits with status 1, even if the program already
printed something. Without `--json`, output still streams as the program runs.

## Use it in your CI

The repository ships a composite GitHub Action. It installs `pcc-lab`, runs `pcc verify` over the `.pcc` files you name, and fails the job when a claim does not go through:

```yaml
- uses: actions/checkout@v4
- uses: simomistralii/pcc-lab@v0.2.0
  id: pcc
  with:
    paths: proofs/*.pcc
- run: echo "verified ${{ steps.pcc.outputs.claims }} claims"
```

`docs/github-action.md` has the worked example, the inputs and what the action deliberately does not do. The action is tested against a program it must reject, so it cannot quietly pass a broken proof.

## Editor support

`editors/` holds a TextMate grammar for `.pcc` and a VS Code manifest, so the files stop rendering as plain text: comments, keywords, contract clauses, types, numbers and calls. `editors/README.md` says how to install it, and says plainly that it is regular expressions, not a language server.

## Repository layout

```
src/pcc/          the language, the verifier, the checker, the compiler, the machine
examples/         programs that verify, and programs rejected on purpose
tests/            341 tests: parsers, provers, checkers, the machine, the CLI, end to end
docs/             language, certificates, trusted base, walkthrough, comparison, demo.gif, banner, CI and specs
editors/          TextMate grammar and a VS Code manifest for .pcc files
bench/            verification timings, and the script that renders the demo
```

## A soundness bug this project had, and fixed

Version 0.2.0 accepted a replay proof for an arithmetic claim. A certificate whose claims all carried `{"rule": "replay", "verdict": "pass"}` verified for any program the checker could regenerate claims for, including programs the verifier rejects: a forged certificate for `examples/invalid/out_of_bounds.pcc` passed `pcc check` on 0.2.0 with "11 claim(s) verified".

That is the one failure mode `IMPACT.md` calls the only one that matters, a checker accepting a false claim. It was found by an end-to-end test suite rather than by review, and it survived every unit test that existed at the time. 0.2.1 refuses it: only claims with no goal may be replayed.

It is written down here rather than quietly fixed, because a verification project that hides the one bug that matters has no standing to make any other claim. If you ran 0.2.0, certificates it accepted are not evidence of anything; re-verify on 0.2.1 or later.

## Status

This is a teaching and comparison artifact, not production software. It is young: one author, one outside contribution merged so far (a rejected-precondition example and its test), no users beyond the examples in this repository. `IMPACT.md` records the numbers honestly, including the ones that are zero. The coverage badge is the number measured by `pytest --cov` at the last release; `IMPACT.md` says how to reproduce it.

Requires Python 3.10 or newer. No dependencies outside the standard library.

## Licence

MIT. See `LICENSE`.
