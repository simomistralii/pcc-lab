"""End-to-end tests: the workflows a user runs, from the command line, start to finish.

The unit tests cover each stage on its own. These run the stages together the way
the README, the walkthrough, the tamper script and the GitHub Action do, and they
feed the command line and the checker the inputs a careless or hostile user would:
files that are not text, paths that cannot be written, and forged certificates.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest
from conftest import EXAMPLES, INVALID, ROOT

from pcc import __version__
from pcc.certificate import build_certificate, claim_to_json
from pcc.cli import main
from pcc.parser import parse_source
from pcc.types import typecheck
from pcc.vcgen import generate

GOOD = sorted(EXAMPLES.glob("*.pcc"))
BAD = sorted(INVALID.glob("*.pcc"))

# Exit codes the CLI promises: 0 ok, 1 a claim or a check failed, 2 bad input.
OK, FAILED, INPUT = 0, 1, 2

# Rejected because a claim cannot be proven (exit 1), or rejected before any claim
# exists because the program is outside the language or the fragment (exit 2).
REJECTED_BY_CLAIMS = {
    "div_by_zero.pcc",
    "missing_requires.pcc",
    "out_of_bounds.pcc",
    "wrong_ensures.pcc",
}
REJECTED_BY_FRONT_END = {
    "no_variant.pcc",
    "nonlinear.pcc",
    "recursion.pcc",
    "uninitialised.pcc",
}


def pcc(capsys, *args: str) -> tuple[int, str, str]:
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    capsys.readouterr()
    code = main(list(args))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def pcc_process(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run ``python -m pcc`` as a separate process, the way a shell would."""
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), *filter(None, [env.get("PYTHONPATH")])]
    )
    return subprocess.run(
        [sys.executable, "-m", "pcc", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def copy_example(tmp_path: Path, name: str, folder: Path = EXAMPLES) -> Path:
    target = tmp_path / name
    shutil.copyfile(folder / name, target)
    return target


def verified_certificate(tmp_path: Path, name: str = "walkthrough.pcc") -> tuple[Path, dict]:
    source = copy_example(tmp_path, name)
    cert = tmp_path / (name + ".cert.json")
    assert main(["verify", str(source), "-o", str(cert)]) == OK
    return source, json.loads(cert.read_text(encoding="utf-8"))


def no_traceback(text: str) -> None:
    assert "Traceback" not in text, text


# --- the whole pipeline, as a separate process ----------------------------------


def test_the_whole_pipeline_runs_as_a_separate_process(tmp_path):
    source = copy_example(tmp_path, "walkthrough.pcc")

    version = pcc_process("--version")
    assert version.returncode == OK
    assert version.stdout.strip() == f"pcc {__version__}"

    explain = pcc_process("explain", source.name, cwd=tmp_path)
    assert explain.returncode == OK, explain.stderr
    assert explain.stdout.startswith("14 claim(s)")

    # With no -o, the certificate goes next to the source.
    verify = pcc_process("verify", source.name, cwd=tmp_path)
    assert verify.returncode == OK, verify.stderr
    cert = tmp_path / "walkthrough.pcc.cert.json"
    assert cert.exists()
    assert re.match(
        r"verified 14 claims in \d+ ms; certificate written to walkthrough\.pcc\.cert\.json\n",
        verify.stdout,
    ), verify.stdout

    check = pcc_process("check", source.name, cert.name, cwd=tmp_path)
    assert check.returncode == OK, check.stderr
    assert check.stdout == "certificate accepted: 14 claim(s) verified\n"

    run = pcc_process("run", source.name, cwd=tmp_path)
    assert run.returncode == OK, run.stderr
    assert run.stdout.startswith("returned 4 after ")

    compiled = pcc_process("compile", source.name, "-o", "walkthrough.json", cwd=tmp_path)
    assert compiled.returncode == OK, compiled.stderr
    assert json.loads((tmp_path / "walkthrough.json").read_text())["entry"] == "main"


def test_a_rejected_program_fails_as_a_separate_process(tmp_path):
    source = copy_example(tmp_path, "out_of_bounds.pcc", INVALID)
    result = pcc_process("verify", source.name, cwd=tmp_path)
    assert result.returncode == FAILED
    assert "verification failed" in result.stdout
    assert not (tmp_path / "out_of_bounds.pcc.cert.json").exists()


# --- what the documentation says the commands print ------------------------------


def console_block(text: str, command: str) -> list[str]:
    """The output lines shown under ``$ command`` in a markdown console block."""
    lines = text.splitlines()
    start = lines.index(f"$ {command}") + 1
    out = []
    for line in lines[start:]:
        if line.startswith("$ ") or line.startswith("```"):
            break
        out.append(line)
    return out


def test_readme_try_it_output_matches_the_tool(tmp_path, capsys, monkeypatch):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    monkeypatch.chdir(ROOT)
    cert = tmp_path / "walkthrough.cert.json"

    shown = console_block(readme, "pcc verify examples/walkthrough.pcc")
    code, out, _ = pcc(capsys, "verify", "examples/walkthrough.pcc", "-o", str(cert))
    assert code == OK
    actual = out.splitlines()
    timing = re.compile(r"in \d+ ms")
    assert timing.sub("in N ms", shown[0]).split(";")[0] == timing.sub(
        "in N ms", actual[0]
    ).split(";")[0]
    assert actual[1:] == shown[1:]

    shown_check = console_block(
        readme, "pcc check examples/walkthrough.pcc examples/walkthrough.pcc.cert.json"
    )
    code, out, _ = pcc(capsys, "check", "examples/walkthrough.pcc", str(cert))
    assert code == OK
    assert out.splitlines() == shown_check


def test_walkthrough_explain_lists_the_claims_the_tool_makes(capsys):
    doc = (ROOT / "docs" / "walkthrough.md").read_text(encoding="utf-8")
    shown = [
        line.split()[:4]
        for line in console_block(doc, "pcc explain examples/walkthrough.pcc")[1:]
        if not line.strip().startswith("assume")
    ]
    code, out, _ = pcc(capsys, "explain", str(EXAMPLES / "walkthrough.pcc"), "--json")
    assert code == OK
    actual = [[c["id"], c["kind"], "line", str(c["line"])] for c in json.loads(out)]
    assert shown == actual


def test_walkthrough_one_byte_change_is_refused_and_restoring_it_is_accepted(
    tmp_path, capsys
):
    source = copy_example(tmp_path, "walkthrough.pcc")
    cert = tmp_path / "walkthrough.pcc.cert.json"
    assert pcc(capsys, "verify", str(source), "-o", str(cert))[0] == OK
    original = source.read_bytes()

    source.write_bytes(original + b"\n")
    code, out, _ = pcc(capsys, "check", str(source), str(cert))
    assert code == FAILED
    assert "the certificate is about a different program" in out

    source.write_bytes(original)
    code, out, _ = pcc(capsys, "check", str(source), str(cert))
    assert code == OK
    assert out == "certificate accepted: 14 claim(s) verified\n"


def test_a_certificate_follows_the_text_not_the_file_name(tmp_path, capsys):
    source = copy_example(tmp_path, "gcd.pcc")
    cert = tmp_path / "gcd.cert.json"
    assert pcc(capsys, "verify", str(source), "-o", str(cert))[0] == OK

    elsewhere = tmp_path / "moved"
    elsewhere.mkdir()
    shutil.copyfile(source, elsewhere / "renamed.pcc")
    shutil.copyfile(cert, elsewhere / "renamed.cert.json")
    code, out, _ = pcc(
        capsys, "check", str(elsewhere / "renamed.pcc"), str(elsewhere / "renamed.cert.json")
    )
    assert code == OK, out


def test_verify_json_describes_the_certificate_it_wrote(tmp_path, capsys):
    source = copy_example(tmp_path, "sum.pcc")
    cert = tmp_path / "sum.cert.json"
    code, out, _ = pcc(capsys, "verify", str(source), "-o", str(cert), "--json")
    assert code == OK
    payload = json.loads(out)
    assert payload["certificate"] == str(cert)
    assert payload["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    assert sum(payload["by_kind"].values()) == payload["claims"]
    written = json.loads(cert.read_text())
    assert written["source"]["sha256"] == payload["sha256"]
    assert written["summary"]["claims"] == payload["claims"]


@pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")
def test_tamper_script_prints_what_the_readme_shows(tmp_path):
    bindir = Path(sys.executable).parent
    if shutil.which("pcc", path=str(bindir)) is None:
        pytest.skip("the pcc console script is not installed next to this interpreter")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    shown = console_block(readme, "bash examples/tamper.sh examples/walkthrough.pcc")

    source = copy_example(tmp_path, "walkthrough.pcc")
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([str(bindir), env.get("PATH", "")])
    result = subprocess.run(
        ["bash", str(EXAMPLES / "tamper.sh"), str(source)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == OK, result.stderr
    assert result.stdout.splitlines() == shown


# --- verify, check, then run without the checks the certificate covers ----------


@pytest.mark.parametrize("path", GOOD, ids=lambda p: p.name)
def test_every_example_verifies_checks_and_runs_the_same_with_checks_elided(
    path, tmp_path, capsys
):
    cert = tmp_path / "cert.json"
    assert pcc(capsys, "verify", str(path), "-o", str(cert))[0] == OK
    code, out, _ = pcc(capsys, "check", str(path), str(cert))
    assert code == OK, out

    code, checked, _ = pcc(capsys, "run", str(path))
    assert code == OK
    code, elided, _ = pcc(capsys, "run", str(path), "--no-checks")
    assert code == OK
    value = re.compile(r"^returned (-?\d+) after", re.M)
    assert value.search(checked) and value.search(elided)
    assert value.search(checked).group(1) == value.search(elided).group(1)


def test_eliding_checks_on_an_uncertified_program_still_traps(capsys):
    code, _, err = pcc(capsys, "run", str(INVALID / "out_of_bounds.pcc"), "--no-checks")
    assert code == FAILED
    assert "checks elided" in err


@pytest.mark.parametrize("path", BAD, ids=lambda p: p.name)
def test_every_invalid_example_is_refused_without_a_certificate(path, tmp_path, capsys):
    cert = tmp_path / "cert.json"
    code, out, err = pcc(capsys, "verify", str(path), "-o", str(cert))
    no_traceback(out + err)
    assert not cert.exists()
    if path.name in REJECTED_BY_CLAIMS:
        assert code == FAILED
        assert "verification failed" in out
    else:
        assert path.name in REJECTED_BY_FRONT_END, f"classify {path.name} in this test"
        assert code == INPUT
        assert err.startswith("error: line ")


@pytest.mark.parametrize("name", sorted(REJECTED_BY_CLAIMS))
def test_verify_json_names_the_claims_that_failed(name, tmp_path, capsys):
    code, out, _ = pcc(capsys, "verify", str(INVALID / name), "-o", str(tmp_path / "c"), "--json")
    assert code == FAILED
    payload = json.loads(out)
    assert payload["ok"] is False
    assert payload["failures"]
    for failure in payload["failures"]:
        assert {"id", "kind", "line", "detail", "reason"} <= set(failure)


# --- forged certificates: the checker must not take anyone's word for it ---------


def forge(path: Path, proof: dict) -> tuple[str, dict]:
    """A certificate for every claim the program has, each with the same fake proof."""
    source = path.read_text(encoding="utf-8")
    program = parse_source(source, path.name)
    typecheck(program)
    claims = []
    for vc in generate(program):
        claim = claim_to_json(vc, [(0, Fraction(1))])
        claim["proof"] = copy.deepcopy(proof)
        claims.append(claim)
    return source, build_certificate(claims, path.name, source, "forged")


FAKE_PROOFS = {
    "replay": {"rule": "replay", "verdict": "pass"},
    "one-term-farkas": {"rule": "farkas", "terms": [{"atom": 0, "mult": "1"}]},
}


@pytest.mark.parametrize("proof", sorted(FAKE_PROOFS))
@pytest.mark.parametrize("name", sorted(REJECTED_BY_CLAIMS))
def test_a_forged_certificate_for_an_unsafe_program_is_rejected(name, proof, tmp_path, capsys):
    path = copy_example(tmp_path, name, INVALID)
    _, cert = forge(path, FAKE_PROOFS[proof])
    cert_path = tmp_path / "forged.json"
    cert_path.write_text(json.dumps(cert))
    code, out, err = pcc(capsys, "check", str(path), str(cert_path), "--json")
    no_traceback(out + err)
    assert code == FAILED
    report = json.loads(out)
    assert report["ok"] is False
    assert report["errors"]


@pytest.mark.parametrize("proof", sorted(FAKE_PROOFS))
def test_a_forged_certificate_for_a_safe_program_is_still_rejected(proof, tmp_path, capsys):
    path = copy_example(tmp_path, "walkthrough.pcc")
    _, cert = forge(path, FAKE_PROOFS[proof])
    cert_path = tmp_path / "forged.json"
    cert_path.write_text(json.dumps(cert))
    code, out, _ = pcc(capsys, "check", str(path), str(cert_path))
    assert code == FAILED
    assert "certificate rejected" in out


def first(cert: dict, rule: str) -> dict:
    return next(c for c in cert["claims"] if c["proof"]["rule"] == rule)


MUTATIONS = {
    # The soundness hole: an arithmetic claim discharged by "replay".
    "replay for an arithmetic claim": lambda c: first(c, "farkas").__setitem__(
        "proof", {"rule": "replay", "verdict": "pass"}
    ),
    "farkas for a replay claim": lambda c: first(c, "replay").__setitem__(
        "proof", {"rule": "farkas", "terms": [{"atom": 0, "mult": "1"}]}
    ),
    # Multipliers Fraction would take a very long time to build, or refuse.
    "exponent multiplier": lambda c: first(c, "farkas")["proof"]["terms"][0].__setitem__(
        "mult", "1e999999999"
    ),
    "very long multiplier": lambda c: first(c, "farkas")["proof"]["terms"][0].__setitem__(
        "mult", "9" * 5000
    ),
    "decimal multiplier": lambda c: first(c, "farkas")["proof"]["terms"][0].__setitem__(
        "mult", "1.0"
    ),
    "infinite multiplier": lambda c: first(c, "farkas")["proof"]["terms"][0].__setitem__(
        "mult", "inf"
    ),
    "numeric multiplier": lambda c: first(c, "farkas")["proof"]["terms"][0].__setitem__(
        "mult", 1
    ),
    "string atom": lambda c: first(c, "farkas")["proof"]["terms"][0].__setitem__("atom", "0"),
    "term not an object": lambda c: first(c, "farkas")["proof"].__setitem__("terms", [1]),
    "no terms": lambda c: first(c, "farkas")["proof"].__setitem__("terms", []),
    # Fields of the wrong type, which used to crash the checker.
    "numeric claim id": lambda c: first(c, "farkas").__setitem__("id", 5),
    "list claim id": lambda c: first(c, "farkas").__setitem__("id", ["fill#2"]),
    "list kind": lambda c: first(c, "farkas").__setitem__("kind", ["bounds"]),
    "numeric premises": lambda c: first(c, "farkas").__setitem__("premises", 3),
    "null premises": lambda c: first(c, "farkas").__setitem__("premises", None),
    "numeric premise": lambda c: first(c, "farkas").__setitem__("premises", [0]),
    "list goal": lambda c: first(c, "farkas").__setitem__("goal", []),
    "boolean version": lambda c: c.__setitem__("certificate_version", True),
    "version 2": lambda c: c.__setitem__("certificate_version", 2),
    "short hash": lambda c: c["source"].__setitem__("sha256", "00"),
    "no source": lambda c: c.pop("source"),
    "no claims": lambda c: c.__setitem__("claims", []),
    "claims not a list": lambda c: c.__setitem__("claims", {}),
    "a missing field": lambda c: first(c, "farkas").pop("premises"),
    "a dropped claim": lambda c: c["claims"].remove(first(c, "farkas")),
    "a claim the program does not need": lambda c: c["claims"].append(
        dict(copy.deepcopy(first(c, "farkas")), id="fill#99")
    ),
}


@pytest.mark.parametrize("mutation", sorted(MUTATIONS))
def test_a_malformed_certificate_is_rejected_cleanly(mutation, tmp_path, capsys):
    source, cert = verified_certificate(tmp_path)
    bad = copy.deepcopy(cert)
    MUTATIONS[mutation](bad)
    cert_path = tmp_path / "bad.json"
    cert_path.write_text(json.dumps(bad))
    code, out, err = pcc(capsys, "check", str(source), str(cert_path), "--json")
    no_traceback(out + err)
    assert code == FAILED, out
    report = json.loads(out)
    assert report["ok"] is False
    assert report["errors"]


HARMLESS = {
    "claims reordered": lambda c: c["claims"].reverse(),
    "summary changed": lambda c: c["summary"].__setitem__("claims", 999),
    "tool version changed": lambda c: c["tool"].__setitem__("version", "9.9.9"),
    "source name changed": lambda c: c["source"].__setitem__("name", "elsewhere.pcc"),
}


@pytest.mark.parametrize("change", sorted(HARMLESS))
def test_what_the_checker_ignores_does_not_matter(change, tmp_path, capsys):
    source, cert = verified_certificate(tmp_path)
    changed = copy.deepcopy(cert)
    HARMLESS[change](changed)
    cert_path = tmp_path / "changed.json"
    cert_path.write_text(json.dumps(changed))
    code, out, _ = pcc(capsys, "check", str(source), str(cert_path))
    assert code == OK, out


# --- bad input on the command line ------------------------------------------------


NOT_UTF8 = b"\xff\xfe fn main() -> int { return 0; }\n"


@pytest.mark.parametrize("command", ["verify", "run", "compile", "explain"])
def test_a_source_that_is_not_text_is_an_input_error(command, tmp_path, capsys):
    source = tmp_path / "binary.pcc"
    source.write_bytes(NOT_UTF8)
    code, out, err = pcc(capsys, command, str(source))
    no_traceback(out + err)
    assert code == INPUT
    assert "not UTF-8" in err


def test_check_with_a_source_that_is_not_text_is_an_input_error(tmp_path, capsys):
    source = tmp_path / "binary.pcc"
    source.write_bytes(NOT_UTF8)
    _, cert = verified_certificate(tmp_path)
    cert_path = tmp_path / "cert.json"
    cert_path.write_text(json.dumps(cert))
    code, _, err = pcc(capsys, "check", str(source), str(cert_path))
    assert code == INPUT
    assert "not UTF-8" in err


def test_check_with_a_certificate_that_is_not_text_is_an_input_error(tmp_path, capsys):
    cert_path = tmp_path / "cert.json"
    cert_path.write_bytes(b"\xff\xfe{}")
    code, _, err = pcc(capsys, "check", str(EXAMPLES / "sum.pcc"), str(cert_path))
    assert code == INPUT
    assert "not UTF-8" in err


@pytest.mark.parametrize("command", ["verify", "compile"])
def test_an_output_path_that_cannot_be_written_is_an_input_error(command, tmp_path, capsys):
    output = tmp_path / "no-such-folder" / "out.json"
    code, out, err = pcc(capsys, command, str(EXAMPLES / "sum.pcc"), "-o", str(output))
    no_traceback(out + err)
    assert code == INPUT
    assert err.startswith(f"error: cannot write {output}")


@pytest.mark.parametrize("command", ["verify", "run", "compile", "explain"])
def test_a_folder_as_the_source_is_an_input_error(command, capsys):
    code, out, err = pcc(capsys, command, str(EXAMPLES))
    no_traceback(out + err)
    assert code == INPUT
    assert err.startswith("error: cannot read")


@pytest.mark.parametrize("command", ["verify", "run", "compile", "explain"])
def test_an_empty_source_is_an_input_error(command, tmp_path, capsys):
    source = tmp_path / "empty.pcc"
    source.write_text("")
    code, _, err = pcc(capsys, command, str(source))
    assert code == INPUT
    assert "empty program" in err


def test_running_a_function_without_its_arguments_is_refused(capsys):
    # gcd requires a > 0 and b > 0; running it on zeros it never asked for used to
    # return 0, which its own postcondition rules out.
    code, out, err = pcc(capsys, "run", str(EXAMPLES / "gcd.pcc"), "--entry", "gcd")
    assert code == FAILED
    assert "takes 2 argument(s)" in err
    assert "returned" not in out


def test_an_empty_argument_list_is_not_the_right_arguments(capsys):
    code, _, err = pcc(capsys, "run", str(EXAMPLES / "gcd.pcc"), "--entry", "gcd", "--args", "")
    assert code == FAILED
    assert "takes 2 argument(s)" in err


@pytest.mark.parametrize("value", ["0", "-5", "many"])
def test_a_step_limit_must_be_a_positive_integer(value, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["run", str(EXAMPLES / "gcd.pcc"), "--max-steps", value])
    assert exc.value.code == INPUT
    assert "--max-steps" in capsys.readouterr().err


def test_a_small_step_limit_traps(capsys):
    code, _, err = pcc(capsys, "run", str(EXAMPLES / "gcd.pcc"), "--max-steps", "1")
    assert code == FAILED
    assert "step limit of 1 exceeded" in err


# --- the GitHub Action's verify step, run as the action runs it --------------------


def action_verify_script() -> str:
    """The shell script of the action's ``verify`` step, read from action.yml."""
    lines = (ROOT / "action.yml").read_text(encoding="utf-8").splitlines()
    start = lines.index("      id: verify")
    run = next(i for i in range(start, len(lines)) if lines[i] == "      run: |")
    body = []
    for line in lines[run + 1 :]:
        if line and not line.startswith("        "):
            break
        body.append(line[8:])
    return "\n".join(body) + "\n"


def run_action(tmp_path: Path, paths: str) -> tuple[subprocess.CompletedProcess[str], str]:
    bindir = Path(sys.executable).parent
    if shutil.which("pcc", path=str(bindir)) is None:
        pytest.skip("the pcc console script is not installed next to this interpreter")
    output = tmp_path / "github_output"
    output.write_text("")
    env = dict(os.environ)
    env.update(
        PATH=os.pathsep.join([str(bindir), env.get("PATH", "")]),
        PCC_PATHS=paths,
        PCC_EXTRA_ARGS="",
        GITHUB_OUTPUT=str(output),
    )
    result = subprocess.run(
        ["bash", "-c", action_verify_script()],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    return result, output.read_text()


needs_gnu_shell = pytest.mark.skipif(
    not sys.platform.startswith("linux") or shutil.which("bash") is None,
    reason="the action's step runs bash with GNU mktemp, as on ubuntu-latest",
)


@needs_gnu_shell
def test_action_adds_up_the_claims_of_every_file(tmp_path, capsys):
    result, output = run_action(tmp_path, "examples/walkthrough.pcc examples/gcd.pcc")
    assert result.returncode == 0, result.stdout + result.stderr
    expected = 0
    for name in ("walkthrough.pcc", "gcd.pcc"):
        _, out, _ = pcc(
            capsys, "verify", str(EXAMPLES / name), "-o", str(tmp_path / "c.json"), "--json"
        )
        expected += json.loads(out)["claims"]
    assert f"claims={expected}" in output.splitlines()
    assert "ok: examples/walkthrough.pcc (14 claims)" in result.stdout


@needs_gnu_shell
def test_action_fails_when_one_file_does_not_verify(tmp_path):
    result, _ = run_action(
        tmp_path, "examples/walkthrough.pcc examples/invalid/out_of_bounds.pcc"
    )
    assert result.returncode == 1
    assert "ok: examples/walkthrough.pcc (14 claims)" in result.stdout
    assert "::error file=examples/invalid/out_of_bounds.pcc::" in result.stdout
    assert "1 file(s) did not verify" in result.stdout


@needs_gnu_shell
def test_action_fails_when_no_file_matches(tmp_path):
    result, output = run_action(tmp_path, "no-such-folder/*.pcc")
    assert result.returncode == 1
    assert "::error::no files matched: no-such-folder/*.pcc" in result.stdout
    assert "claims=" not in output


@needs_gnu_shell
def test_action_fails_when_one_glob_of_several_matches_nothing(tmp_path):
    result, _ = run_action(tmp_path, "examples/gcd.pcc no-such-folder/*.pcc")
    assert result.returncode == 1
    assert "ok: examples/gcd.pcc" in result.stdout
    assert "::error::no files matched: no-such-folder/*.pcc" in result.stdout


@needs_gnu_shell
def test_action_fails_when_given_no_paths(tmp_path):
    result, output = run_action(tmp_path, "   ")
    assert result.returncode == 1
    assert "::error::no files matched" in result.stdout
    assert "claims=" not in output


@needs_gnu_shell
def test_action_expands_globs(tmp_path):
    result, output = run_action(tmp_path, "examples/*.pcc")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.count("ok: ") == len(GOOD)
    assert re.search(r"^claims=\d+$", output, re.M)
