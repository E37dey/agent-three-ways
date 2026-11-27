"""Ground truth is deterministic and the committed file matches the data."""

from evals.make_ground_truth import OUT, build, dump


def test_ground_truth_is_deterministic():
    assert dump(build()) == dump(build())


def test_committed_questions_match_regeneration():
    assert OUT.read_text(encoding="utf-8") == dump(build()), "run evals/make_ground_truth.py and commit"


def test_fifteen_questions_cover_all_tasks_and_both_languages():
    qs = build()
    assert len(qs) == 15 and len({q["id"] for q in qs}) == 15
    assert {q["task"] for q in qs} == {"top_downtime", "oee_day", "stock_risk", "late_line"}
    assert {q["lang"] for q in qs} == {"he", "en"}
    assert all(q["expect"] for q in qs)
