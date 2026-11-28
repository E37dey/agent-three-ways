"""Grade a free-text answer (Hebrew or English) against ground-truth checks.

Checks, all of which must pass:
* ``ids_in_order``: every id appears, and the ids can be read in this order: each one has a mention
  after a mention of the one before it (an intro sentence that names them in another order, followed
  by a ranked list, still passes; a list in the wrong order does not);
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


# Small counts written as words ("Three materials", "שלושה חומרים"). Hebrew starts at 2,
# because "אחד"/"אחת" are too common as pronouns ("אף אחד") to read as the number 1.
_WORDS = {1: ["one"], 2: ["two", "שניים", "שתיים", "שני", "שתי"], 3: ["three", "שלושה", "שלוש"],
          4: ["four", "ארבעה", "ארבע"], 5: ["five", "חמישה", "חמש"], 6: ["six", "שישה", "שש"],
          7: ["seven", "שבעה", "שבע"], 8: ["eight", "שמונה"], 9: ["nine", "תשעה", "תשע"], 10: ["ten", "עשרה", "עשר"]}
WORD_NUMS = {w: float(n) for n, ws in _WORDS.items() for w in ws}
WORD_RE = re.compile(r"(?<![\w])(?:[והבלמש]-?)?(" + "|".join(sorted(WORD_NUMS, key=len, reverse=True)) + r")(?![\w])",
                     re.IGNORECASE)


def extract_numbers(text: str) -> list[float]:
    t = DATE_RE.sub(" ", ID_RE.sub(" ", text))
    nums = [float(m.group(0).replace(",", "")) for m in NUM_RE.finditer(t)]
    return nums + [WORD_NUMS[m.group(1).lower()] for m in WORD_RE.finditer(t)]


def _in_order(text: str, want: list[str]) -> bool:
    """Each wanted id has a mention after a mention of the previous one (greedy, earliest first)."""
    pos = -1
    mentions = [(m.start(), m.group(0).upper()) for m in ID_RE.finditer(text)]
    for i in want:
        nxt = [p for p, x in mentions if x == i and p > pos]
        if not nxt:
            return False
        pos = nxt[0]
    return True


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
        ok = not missing and _in_order(answer, want)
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
