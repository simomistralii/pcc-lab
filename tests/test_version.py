from __future__ import annotations

import re

from conftest import EXAMPLES, ROOT

import pcc
from pcc.verifier import verify_file, verify_source


def test_package_version_matches_pyproject():
    match = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(), re.M)
    assert match
    assert pcc.__version__ == match.group(1)


def test_certificate_records_the_package_version_by_default():
    result = verify_file(EXAMPLES / "walkthrough.pcc")
    assert result.ok
    assert result.certificate is not None
    assert result.certificate["tool"]["version"] == pcc.__version__


def test_an_explicit_tool_version_is_kept():
    result = verify_source("fn main() -> int { return 1; }", tool_version="9.9.9")
    assert result.ok
    assert result.certificate is not None
    assert result.certificate["tool"]["version"] == "9.9.9"
