"""Offline replay end to end: one question per task family through all three approaches."""

import json

import run
from config import REPORT

QIDS = "q01,q07,q10,q13"


def test_offline_run_passes_and_writes_results():
    rc = run.main(["--mode", "offline", "--tokens", "estimate", "--questions", QIDS, "--out", "results-smoke.json"])
    path = REPORT / "results-smoke.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    finally:
        path.unlink(missing_ok=True)
    assert rc == 0
    rs = data["results"]
    assert len(rs) == 12 and all(r["passed"] for r in rs)
    assert data["meta"]["token_mode"] == "estimate"
    by = {(r["approach"], r["qid"]): r for r in rs}
    for qid in QIDS.split(","):
        mcp, skill, code = by["mcp_tools", qid], by["skill", qid], by["code_exec", qid]
        # every approach reached the same governed server
        assert mcp["audited_calls"] == skill["audited_calls"] == code["audited_calls"] > 0
        # MCP: all 10 tool definitions are in every request
        assert mcp["final_context"]["tool_definitions"] > skill["final_context"]["tool_definitions"]
        # Skill: level 1 metadata always, level 2 body loaded on demand, scripts never read
        assert skill["final_context"]["skill_metadata"] > 0 and skill["final_context"]["skill_body"] > 0
        assert not any("/scripts/" in f for f in skill["loaded_files"])
        # Code: tool results stayed in the child process; only stdout came back
        assert code["offcontext_tokens"] > code["final_context"]["script_output"]
        assert "mcp_result" not in code["final_context"] and "mcp_result" not in skill["final_context"]
        assert all(r["rounds"] <= 12 for r in (mcp, skill, code))
    # level 3 reference only when the question asks what a factor means (q07 does, q01 does not)
    assert by["skill", "q07"]["final_context"].get("skill_reference", 0) > 0
    assert by["skill", "q01"]["final_context"].get("skill_reference", 0) == 0
    # the big multi-step task is where MCP's context grows most
    assert by["mcp_tools", "q01"]["peak_context"] > 5 * by["skill", "q01"]["peak_context"]
