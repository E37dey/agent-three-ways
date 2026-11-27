"""Grade a free-text answer (Hebrew or English) against ground-truth checks.

Checks, all of which must pass:
* ``ids_in_order``: every id appears, and their first mentions are in this order;
* ``ids_all``: every id appears (any order);
* ``numbers``: for each expected value some number in the answer is within ``tol``;
  with ``pct: true`` the value is a fraction and the answer may say 74.6% or 0.746;
* ``terms_any``: for each group, at least one of the terms appears (case-insensitive).

Before numbers are extracted, ids (CNC-03, WO-26043, RM-CB-12) and ISO dates are
removed, so "CNC-03" does not count as the number 3 and dates are not counts.

Known limit: a number check only asks "does this value appear somewhere". A wrong
answer that happens to contain the right number elsewhere would pass that one
check (it would still need every other check to pass).
"""

from __future__ import annotations

import re
from typing import Any

ID_RE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2,4}-(?:[A-Z]{2}-)?\d{2,6}(?![0-9])", re.IGNORECASE)
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
NUM_RE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def extract_ids(text: str) -> list[str]:
    """Ids in order of first mention, upper-cased, without duplicates."""
    seen: list[str] = []
    for m in ID_RE.finditer(text):
        i = m.group(0).upper()
        if i not in seen:
            seen.append(i)
    return seen


def extract_numbers(text: str) -> list[float]:
    t = DATE_RE.sub(" ", ID_RE.sub(" ", text))
    return [float(m.group(0).replace(",", "")) for m in NUM_RE.finditer(t)]


def _num_ok(nums: list[float], value: float, tol: float, pct: bool) -> bool:
    for x in nums:
        if abs(x - value) <= tol + 1e-9:
            return True
        if pct and abs(x - value * 100) <= tol * 100 + 1e-9:
            return True
    return False


def grade(answer: str, expect: dict[str, Any]) -> dict[str, Any]:
    answer = answer or ""
    ids, nums, low = extract_ids(answer), extract_numbers(answer), answer.casefold()
    checks: list[dict[str, Any]] = []

    if "ids_in_order" in expect:
        want = [i.upper() for i in expect["ids_in_order"]]
        missing = [i for i in want if i not in ids]
        order = [i for i in ids if i in want]
        ok = not missing and order == want
        checks.append({"check": "ids_in_order", "ok": ok,
                       "detail": f"missing {missing}" if missing else f"order {order}"})
    if "ids_all" in expect:
        missing = [i for i in (x.upper() for x in expect["ids_all"]) if i not in ids]
        checks.append({"check": "ids_all", "ok": not missing, "detail": f"missing {missing}" if missing else "all present"})
    for n in expect.get("numbers", []):
        ok = _num_ok(nums, float(n["value"]), float(n.get("tol", 0)), bool(n.get("pct")))
        checks.append({"check": f"number {n.get('label', n['value'])}", "ok": ok,
                       "detail": f"want {n['value']} +/- {n.get('tol', 0)}"})
    for group in expect.get("terms_any", []):
        ok = any(term.casefold() in low for term in group)
        checks.append({"check": f"terms {group}", "ok": ok, "detail": ""})

    return {"passed": bool(checks) and all(c["ok"] for c in checks), "checks": checks}
