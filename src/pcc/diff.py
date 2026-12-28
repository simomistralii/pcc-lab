"""Read-only certificate document comparison, not proof verification."""

from __future__ import annotations

import json
from typing import Any


def _display_id(value: str) -> str:
    # Certificate IDs come from documents; escape control characters in output.
    return json.dumps(value)[1:-1]


def compare_certificates(old: dict[str, Any], new: dict[str, Any]) -> tuple[bool, list[str]]:
    """Compare two shape-validated documents by ID without checking any proofs."""
    old_claims = {claim["id"]: claim for claim in old["claims"]}
    new_claims = {claim["id"]: claim for claim in new["claims"]}
    same_source = old["source"]["sha256"] == new["source"]["sha256"]
    lines = []
    if not same_source:
        lines.append("different source hashes: claim IDs may refer to different programs")
    lines.append("certificate comparison only; not proof verification")
    removed = sorted(old_claims.keys() - new_claims.keys())
    added = sorted(new_claims.keys() - old_claims.keys())
    changed = sorted(
        key for key in old_claims.keys() & new_claims.keys()
        if json.dumps(old_claims[key], sort_keys=True)
        != json.dumps(new_claims[key], sort_keys=True)
    )
    for label, ids in (("removed", removed), ("added", added)):
        lines.append(f"{label}:")
        lines.extend(f"  {_display_id(key)}" for key in ids)
        if not ids:
            lines.append("  (none)")
    lines.append("changed:")
    if not changed:
        lines.append("  (none)")
    for key in changed:
        before, after = old_claims[key], new_claims[key]
        old_goal = json.dumps(before["goal"], sort_keys=True)
        new_goal = json.dumps(after["goal"], sort_keys=True)
        lines.append(f"  {_display_id(key)}: {old_goal} -> {new_goal}")
        if before["premises"] != after["premises"]:
            old_premises = json.dumps(before["premises"])
            new_premises = json.dumps(after["premises"])
            lines.append(f"    premises changed: {old_premises} -> {new_premises}")
        other = {"goal", "premises"}
        before_other = {k: v for k, v in before.items() if k not in other}
        after_other = {k: v for k, v in after.items() if k not in other}
        if json.dumps(before_other, sort_keys=True) != json.dumps(after_other, sort_keys=True):
            lines.append("    other claim fields changed")
    return same_source and not (removed or added or changed), lines
