"""The grader passes correct answers (Hebrew and English) and fails wrong ones."""

import pytest

from evals.grade import extract_ids, extract_numbers, grade
from evals.make_ground_truth import load

TOP = {"ids_in_order": ["CNC-06", "CNC-05", "CNC-01"],
       "numbers": [{"value": 1929, "tol": 0}, {"value": 1861, "tol": 0}, {"value": 1665, "tol": 0},
                   {"value": 22, "tol": 0}, {"value": 11, "tol": 0}, {"value": 12, "tol": 0}, {"value": 6, "tol": 0}]}
OEE = {"ids_all": ["CNC-03"], "numbers": [{"value": 0.746, "tol": 0.002, "pct": True}],
       "terms_any": [["availability", "זמינות"]]}

GOOD_EN = ("CNC-06 lost 1,929 min, CNC-05 1861 min and CNC-01 1,665 min. Line A: 22 open, 11 late. "
           "Line B: 12 open, 6 late.")
GOOD_HE = ("המכונות: CNC-06 עם 1,929 דקות, אחריה CNC-05 עם 1,861 דקות ו-CNC-01 עם 1,665 דקות. "
           "בקו A יש 22 הזמנות פתוחות ו-11 באיחור, בקו B יש 12 פתוחות ו-6 באיחור.")


def test_correct_english_and_hebrew_pass():
    assert grade(GOOD_EN, TOP)["passed"]
    assert grade(GOOD_HE, TOP)["passed"]


@pytest.mark.parametrize("bad", [
    GOOD_EN.replace("1,929", "1,930"),                      # wrong minutes
    GOOD_EN.replace("CNC-01", "CNC-02"),                    # wrong machine
    GOOD_EN.replace("6 late", "7 late"),                    # wrong count
    "CNC-05 1861, CNC-06 1929, CNC-01 1665. A: 22 open 11 late. B: 12 open 6 late.",  # wrong order
    "",                                                     # empty
])
def test_wrong_answers_fail(bad):
    assert not grade(bad, TOP)["passed"]


def test_percent_or_fraction_with_tolerance():
    assert grade("CNC-03 OEE was 74.6%, weakest is availability", OEE)["passed"]
    assert grade("ה-OEE של CNC-03 היה 0.747, הרכיב החלש: זמינות", OEE)["passed"]
    assert not grade("CNC-03 OEE was 75.2%, weakest is availability", OEE)["passed"]
    assert not grade("CNC-03 OEE was 74.6%, weakest is quality", OEE)["passed"]


def test_ids_and_dates_are_not_numbers():
    assert extract_numbers("CNC-03 on 2026-09-15 and WO-26043") == []
    assert extract_numbers("ב-2026-09-15 היו 1,234.5 דקות") == [1234.5]


def test_ids_next_to_hebrew_and_case():
    assert extract_ids("ל-CNC-03 ואחריה cnc-07, וגם RM-CB-12 ו-WO-26075") == ["CNC-03", "CNC-07", "RM-CB-12", "WO-26075"]


def test_every_ground_truth_fact_answer_passes():
    """The composed answer from the ground-truth facts passes, in the question's language."""
    from tasks.compose import compose
    for q in load():
        assert grade(compose(q["task"], q["lang"], q["facts"]), q["expect"])["passed"], q["id"]


def test_intro_sentence_then_ranked_list_passes():
    """Live run, code_exec q03: the intro names the machines by line, the ranked list is correct."""
    ans = ("CNC-04 בקו A, ו-CNC-06 ו-CNC-05 בקו B. 1. CNC-06 1,929 דקות 2. CNC-05 1,861 3. CNC-01 1,665. "
           "בקו A יש 22 פתוחות ו-11 באיחור, בקו B יש 12 פתוחות ו-6 באיחור.")
    assert grade(ans, TOP)["passed"]


def test_small_counts_written_as_words():
    assert 3.0 in extract_numbers("Three materials are at or below their reorder point.")
    assert 3.0 in extract_numbers("שלושה חומרים מתחת לנקודת ההזמנה")
    assert extract_numbers("someone said none; אף אחד") == []
