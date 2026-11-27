"""A run_python error fails that question only; the offline run continues and keeps per-run file paths apart."""

import approaches.code_exec.harness as h
from approaches.base import ToolOutput
from approaches.code_exec.harness import CodeExec
from common.runner import OfflineDriver
from evals.make_ground_truth import load
from run import run_all


def test_run_python_error_records_fail_and_run_continues(monkeypatch):
    qs = [q for q in load() if q["id"] in ("q10", "q13")]
    a = CodeExec()
    real = a.execute
    hit = {"n": 0}

    def flaky(name, args):
        if name == "run_python" and hit["n"] == 0:  # first question's script times out
            hit["n"] += 1
            return ToolOutput("Error: script timed out after 60 s", True, "script_output")
        return real(name, args)

    monkeypatch.setattr(a, "execute", flaky)
    results = run_all([a], qs, OfflineDriver)
    assert len(results) == 2
    first, second = results
    assert not first["passed"] and "tool error" in first["error"] and "timed out" in first["error"]
    assert second["passed"] and second["error"] is None


def test_scratch_and_log_paths_are_unique_per_run():
    a, b = CodeExec(), CodeExec()
    assert a.audit_path != b.audit_path and a.io_path != b.io_path and a.scratch != b.scratch
    assert a.scratch.parent == h.SCRATCH
    out = a.execute("run_python", {"code": "print('ok')"})
    assert not out.is_error and (a.scratch / "agent_0001.py").is_file()
    assert not (b.scratch / "agent_0001.py").exists()
