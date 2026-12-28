from __future__ import annotations

import json

import pytest
from conftest import EXAMPLES, INVALID

from pcc.cli import _print_source_frame, main


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "pcc" in capsys.readouterr().out


def test_verify_writes_a_certificate(tmp_path, capsys):
    out = tmp_path / "sum.cert.json"
    code = main(["verify", str(EXAMPLES / "sum.pcc"), "-o", str(out)])
    assert code == 0
    assert out.exists()
    payload = json.loads(out.read_text())
    assert payload["certificate_version"] == 1
    assert "verified" in capsys.readouterr().out


def test_verify_json_output(tmp_path, capsys):
    out = tmp_path / "sum.cert.json"
    code = main(["verify", str(EXAMPLES / "sum.pcc"), "-o", str(out), "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["claims"] == 13


def test_verify_failure_exit_code(tmp_path, capsys):
    code = main(["verify", str(INVALID / "out_of_bounds.pcc"), "-o", str(tmp_path / "x.json")])
    assert code == 1
    out = capsys.readouterr().out
    assert "verification failed" in out
    assert "bounds" in out


@pytest.mark.parametrize("indent", ["  ", "\t"])
def test_verify_failed_claim_shows_source_frame(tmp_path, capsys, indent):
    source = tmp_path / "bad.pcc"
    failing_line = indent + "return 1 / 0;"
    source.write_text("fn main() -> int {\n\n\n" + failing_line + "\n}\n")
    assert main(["verify", str(source)]) == 1
    text = capsys.readouterr().out.splitlines()
    assert text[0].startswith("verification failed:")
    failure = next(i for i, line in enumerate(text) if "line 4:" in line)
    code, caret = text[failure + 1:failure + 3]
    assert code == "    " + failing_line.expandtabs(4)
    assert caret.index("^") == len(code) - len(code.lstrip())
    assert caret.strip() == "^"
    assert not (tmp_path / "bad.pcc.cert.json").exists()


def test_verify_failed_claim_frame_caps_source_and_preserves_json(tmp_path, capsys):
    source = tmp_path / "long.pcc"
    failing_line = "  return 1 / 0; // " + "x" * 150
    source.write_text("fn main() -> int {\n\n\n" + failing_line + "\n}\n")
    assert main(["verify", str(source)]) == 1
    text = capsys.readouterr().out.splitlines()
    failure = next(i for i, line in enumerate(text) if "line 4:" in line)
    assert text[failure + 1] == "    " + failing_line[:100]
    assert text[failure + 2] == "      ^"
    assert main(["verify", str(source), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is False
    assert report["failures"][0]["line"] == 4
    assert set(report["failures"][0]) == {"id", "kind", "line", "detail", "reason"}


@pytest.mark.parametrize("line_number", [0, 2])
def test_source_frame_ignores_out_of_range_line(capsys, line_number):
    _print_source_frame(["return 1;"], line_number)
    assert capsys.readouterr().out == ""


def test_verify_missing_file_exit_code(capsys):
    code = main(["verify", "/nonexistent-file.pcc"])
    assert code == 2
    assert "error" in capsys.readouterr().err


def test_check_accepts(tmp_path, capsys):
    cert = tmp_path / "sum.cert.json"
    main(["verify", str(EXAMPLES / "sum.pcc"), "-o", str(cert)])
    capsys.readouterr()
    code = main(["check", str(EXAMPLES / "sum.pcc"), str(cert)])
    assert code == 0
    assert "accepted" in capsys.readouterr().out


def test_check_rejects_tampering(tmp_path, capsys):
    cert = tmp_path / "sum.cert.json"
    main(["verify", str(EXAMPLES / "sum.pcc"), "-o", str(cert)])
    payload = json.loads(cert.read_text())
    payload["claims"][0]["kind"] = "assert"
    cert.write_text(json.dumps(payload))
    capsys.readouterr()
    code = main(["check", str(EXAMPLES / "sum.pcc"), str(cert)])
    assert code == 1
    assert "rejected" in capsys.readouterr().out


def test_check_quiet_accepts_without_output(tmp_path, capsys):
    cert = tmp_path / "sum.cert.json"
    assert main(["verify", str(EXAMPLES / "sum.pcc"), "-o", str(cert)]) == 0
    capsys.readouterr()
    code = main(["check", str(EXAMPLES / "sum.pcc"), str(cert), "--quiet"])
    result = capsys.readouterr()
    assert code == 0
    assert result.out == ""
    assert result.err == ""


def test_check_quiet_preserves_rejection_report(tmp_path, capsys):
    cert = tmp_path / "sum.cert.json"
    assert main(["verify", str(EXAMPLES / "sum.pcc"), "-o", str(cert)]) == 0
    payload = json.loads(cert.read_text())
    payload["claims"][0]["kind"] = "assert"
    cert.write_text(json.dumps(payload))
    capsys.readouterr()

    regular_code = main(["check", str(EXAMPLES / "sum.pcc"), str(cert)])
    regular = capsys.readouterr()
    quiet_code = main(["check", str(EXAMPLES / "sum.pcc"), str(cert), "--quiet"])
    quiet = capsys.readouterr()
    assert regular_code == quiet_code == 1
    assert "rejected" in quiet.out
    assert quiet == regular


@pytest.mark.parametrize("accepted", [True, False])
def test_check_json_takes_precedence_over_quiet(tmp_path, capsys, accepted):
    cert = tmp_path / "sum.cert.json"
    assert main(["verify", str(EXAMPLES / "sum.pcc"), "-o", str(cert)]) == 0
    if not accepted:
        payload = json.loads(cert.read_text())
        payload["claims"][0]["kind"] = "assert"
        cert.write_text(json.dumps(payload))
    capsys.readouterr()

    regular_code = main(["check", str(EXAMPLES / "sum.pcc"), str(cert), "--json"])
    regular = capsys.readouterr()
    quiet_code = main(["check", str(EXAMPLES / "sum.pcc"), str(cert), "--quiet", "--json"])
    quiet = capsys.readouterr()
    assert regular_code == quiet_code == (0 if accepted else 1)
    assert json.loads(quiet.out)["ok"] is accepted
    assert quiet == regular


def test_check_missing_file(capsys):
    code = main(["check", str(EXAMPLES / "sum.pcc"), "/nope.json"])
    assert code == 2


def test_check_bad_json(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    code = main(["check", str(EXAMPLES / "sum.pcc"), str(bad)])
    assert code == 2
    assert "JSON" in capsys.readouterr().err


def test_run_prints_the_return_value(capsys):
    code = main(["run", str(EXAMPLES / "gcd.pcc")])
    assert code == 0
    assert "returned 6" in capsys.readouterr().out


def test_run_json_captures_program_output(capsys):
    code = main(["run", str(EXAMPLES / "sum.pcc"), "--json"])
    assert code == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    result = json.loads(captured.out)
    assert result["value"] == 10
    assert result["steps"] > 0
    assert result["output"] == ["10"]


def test_run_json_trap_after_print(tmp_path, capsys):
    source = tmp_path / "trap.pcc"
    source.write_text("fn main() -> int { print(42); return 1 / 0; }", encoding="utf-8")
    code = main(["run", str(source), "--json"])
    assert code == 1
    captured = capsys.readouterr()
    assert captured.err == ""
    result = json.loads(captured.out)
    assert list(result) == ["error"]
    assert "division by zero" in result["error"]


def test_run_reports_traps(capsys):
    code = main(["run", str(INVALID / "div_by_zero.pcc")])
    assert code == 1
    assert "division by zero" in capsys.readouterr().err


def test_run_with_entry_and_args(capsys):
    code = main(["run", str(EXAMPLES / "gcd.pcc"), "--entry", "gcd", "--args", "12,18"])
    assert code == 0
    assert "returned 6" in capsys.readouterr().out


def test_compile_to_stdout(capsys):
    code = main(["compile", str(EXAMPLES / "sum.pcc")])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["format"] == "pcc-bytecode/1"
    assert payload["instructions"]


def test_compile_to_file(tmp_path, capsys):
    out = tmp_path / "prog.json"
    code = main(["compile", str(EXAMPLES / "sum.pcc"), "-o", str(out)])
    assert code == 0
    assert "instructions" in capsys.readouterr().out
    assert json.loads(out.read_text())["entry"] == "main"


def test_explain_lists_claims(capsys):
    code = main(["explain", str(EXAMPLES / "sum.pcc")])
    assert code == 0
    out = capsys.readouterr().out
    assert "claim(s)" in out
    assert "bounds" in out
    assert "assume" in out


def test_explain_json(capsys):
    code = main(["explain", str(EXAMPLES / "sum.pcc"), "--json"])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, list)
    assert {"id", "kind", "line", "goal", "premises"} <= set(payload[0])


def test_explain_fragment_error(capsys):
    code = main(["explain", str(INVALID / "nonlinear.pcc")])
    assert code == 2
    assert "linear fragment" in capsys.readouterr().err


def test_unknown_command_is_a_usage_error():
    with pytest.raises(SystemExit) as exc:
        main(["nonsense"])
    assert exc.value.code == 2


def test_explain_claim_filters_text(capsys):
    path = str(EXAMPLES / "sum.pcc")
    assert main(["explain", path, "--claim", "main#5"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("1 claim(s)\n")
    assert "main#5" in out
    assert "main#4" not in out


def test_explain_claim_filters_json(capsys):
    path = str(EXAMPLES / "sum.pcc")
    assert main(["explain", path, "--json"]) == 0
    expected = [claim for claim in json.loads(capsys.readouterr().out) if claim["id"] == "main#5"]
    assert len(expected) == 1
    assert main(["explain", path, "--claim", "main#5", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == expected


@pytest.mark.parametrize("json_flag", [[], ["--json"]])
def test_explain_claim_missing_lists_ids(capsys, json_flag):
    path = str(EXAMPLES / "sum.pcc")
    assert main(["explain", path, "--json"]) == 0
    ids = [claim["id"] for claim in json.loads(capsys.readouterr().out)]
    assert main(["explain", path, "--claim", "nope", *json_flag]) == 1
    result = capsys.readouterr()
    assert not result.out
    assert "nope" in result.err
    for claim_id in ids:
        assert claim_id in result.err


def test_diff_identical_and_changed_programs(tmp_path, capsys):
    source = tmp_path / "walkthrough.pcc"
    original = (EXAMPLES / "walkthrough.pcc").read_text()
    source.write_text(original)
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    assert main(["verify", str(source), "-o", str(old)]) == 0
    assert main(["verify", str(source), "-o", str(new)]) == 0
    capsys.readouterr()
    assert main(["diff", str(old), str(new)]) == 0
    out = capsys.readouterr().out
    assert "removed:\n  (none)" in out
    assert "added:\n  (none)" in out
    assert "changed:\n  (none)" in out
    assert "not proof verification" in out

    source.write_text(original.replace("requires n >= 0", "requires n >= 1"))
    assert main(["verify", str(source), "-o", str(new)]) == 0
    capsys.readouterr()
    source.unlink()  # diff has only the two JSON documents, not the source.
    before = {c["id"]: c for c in json.loads(old.read_text())["claims"]}
    after = {c["id"]: c for c in json.loads(new.read_text())["claims"]}
    changed = {
        i for i in before.keys() & after.keys()
        if before[i]["premises"] != after[i]["premises"]
    }
    assert changed
    assert main(["diff", str(old), str(new)]) == 1
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("different source hashes")
    assert "premises changed" in out
    assert all(f"  {i}:" in out for i in changed)


def test_diff_document_order_and_other_claim_fields(tmp_path, capsys):
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    assert main(["verify", str(EXAMPLES / "walkthrough.pcc"), "-o", str(old)]) == 0
    payload = json.loads(old.read_text())
    payload["claims"].reverse()
    new.write_text(json.dumps(payload))
    capsys.readouterr()
    assert main(["diff", str(old), str(new)]) == 0
    capsys.readouterr()

    claim = payload["claims"][0]
    claim["detail"] = "different document metadata"
    new.write_text(json.dumps(payload))
    assert main(["diff", str(old), str(new)]) == 1
    out = capsys.readouterr().out
    assert f"  {claim['id']}:" in out and "other claim fields changed" in out


def test_diff_added_removed_and_different_hash(tmp_path, capsys):
    old = tmp_path / "old.json"
    new = tmp_path / "new.json"
    assert main(["verify", str(EXAMPLES / "walkthrough.pcc"), "-o", str(old)]) == 0
    payload = json.loads(old.read_text())
    # Compare document fields only. These are not claims of a valid proof.
    removed = payload["claims"].pop()
    added = dict(removed, id="synthetic-added")
    payload["claims"].append(added)
    new.write_text(json.dumps(payload))
    capsys.readouterr()
    assert main(["diff", str(old), str(new)]) == 1
    out = capsys.readouterr().out
    assert f"removed:\n  {removed['id']}" in out
    assert "added:\n  synthetic-added" in out
    assert "changed:\n  (none)" in out

    payload = json.loads(old.read_text())
    payload["source"]["sha256"] = "1" * 64
    new.write_text(json.dumps(payload))
    assert main(["diff", str(old), str(new)]) == 1
    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("different source hashes")
    assert "changed:\n  (none)" in out


@pytest.mark.parametrize("contents", ["{", "{}", "[]"])
def test_diff_invalid_document(tmp_path, capsys, contents):
    valid = tmp_path / "valid.json"
    invalid = tmp_path / "bad.json"
    assert main(["verify", str(EXAMPLES / "walkthrough.pcc"), "-o", str(valid)]) == 0
    invalid.write_text(contents)
    capsys.readouterr()
    assert main(["diff", str(valid), str(invalid)]) == 2
    output = capsys.readouterr()
    assert "error:" in output.err and str(invalid) in output.err
    assert not output.out


def test_compare_certificates_is_pure_and_checks_exact_field_types(tmp_path, capsys):
    from pcc.certificate import validate_shape
    from pcc.diff import compare_certificates

    cert = tmp_path / "example.json"
    assert main(["verify", str(EXAMPLES / "walkthrough.pcc"), "-o", str(cert)]) == 0
    capsys.readouterr()
    old = validate_shape(json.loads(cert.read_text()))
    new = validate_shape(json.loads(cert.read_text()))
    new["claims"][0]["line"] = float(new["claims"][0]["line"])
    before = json.dumps([old, new], sort_keys=True)
    same, lines = compare_certificates(old, new)
    assert not same
    assert "    other claim fields changed" in lines
    assert json.dumps([old, new], sort_keys=True) == before
