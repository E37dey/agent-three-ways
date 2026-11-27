"""The tool harnesses refuse paths outside their folders, and the runner's guards work."""

from approaches.code_exec.harness import CodeExec
from approaches.skill.harness import SkillApproach


def test_code_exec_blocks_network_and_does_not_leak_env(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake-value-for-test")  # fake; must not reach agent code
    a = CodeExec()
    out = a.execute("run_python", {"code": "import os\nprint('ANTHROPIC_API_KEY' in os.environ)"})
    assert not out.is_error and out.text.strip() == "False"
    out = a.execute("run_python", {"code": "import urllib.request\nurllib.request.urlopen('http://example.com', timeout=3)"})
    assert out.is_error and "network access is disabled" in out.text


def test_code_exec_timeout(monkeypatch):
    import approaches.code_exec.harness as h
    monkeypatch.setattr(h, "TOOL_TIMEOUT_S", 2)
    out = CodeExec().execute("run_python", {"code": "import time\ntime.sleep(10)"})
    assert out.is_error and "timed out" in out.text


def test_code_exec_paths_stay_in_workspace():
    a = CodeExec()
    assert a.execute("read_file", {"path": "../harness.py"}).is_error
    assert a.execute("list_dir", {"path": "../../.."}).is_error
    assert "downtime_pareto.py" in a.execute("list_dir", {"path": "servers/factory"}).text


def test_skill_tools_are_restricted():
    a = SkillApproach()
    assert a.execute("read_file", {"path": "config.py"}).is_error
    assert a.execute("read_file", {"path": "skills/../run.py"}).is_error
    assert a.execute("run_script", {"skill": "factory-analyst", "script": "../../run.py"}).is_error
    assert a.execute("run_script", {"skill": "factory-analyst", "script": "_factory.py"}).is_error
    assert a.execute("run_script", {"skill": "nope", "script": "stock_risk.py"}).is_error
    ok = a.execute("run_script", {"skill": "factory-analyst", "script": "stock_risk.py", "args": []})
    assert not ok.is_error and "TL-IN-01" in ok.text
