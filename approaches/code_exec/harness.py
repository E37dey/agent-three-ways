"""Approach C: the agent writes and runs code against the MCP server exposed as files.

What the model gets: three small generic tools (list_dir, read_file, run_python).
It discovers servers/factory/ by listing it, reads only the wrapper files it
needs, writes a script, and runs it. Tool results flow between wrappers inside
the child process; only what the script prints enters the context.

run_python is a subprocess with a timeout, a fixed working directory, a reduced
environment and a best-effort socket block. It is NOT a sandbox: see
common/sandbox.py. Production needs anthropics/sandbox-runtime, a container,
E2B, or Anthropic's server-side code execution tool.
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

from approaches.base import Approach, Calls, Final, ToolOutput, tool_json
from approaches.mcp_tools.harness import audit_lines
from approaches.skill.harness import offcontext_report
from common import sandbox
from config import RUNS, TOOL_TIMEOUT_S, run_tag
from tasks.compose import compose

WORKSPACE = Path(__file__).resolve().parent / "workspace"
SCRATCH = WORKSPACE / ".scratch"

TOOLS = [
    {"name": "list_dir",
     "description": "List files and folders in a workspace directory. Start with servers/ to discover which MCP "
                    "servers are available as Python modules.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Directory relative "
                      "to the workspace root, for example servers/factory"}}, "required": ["path"],
                      "additionalProperties": False}},
    {"name": "read_file",
     "description": "Read a text file in the workspace, for example a wrapper's signature and docstring. Read only the "
                    "wrappers you need.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"],
                      "additionalProperties": False}},
    {"name": "run_python",
     "description": "Run a Python 3 script with the workspace as working directory and on sys.path, so "
                    "`from servers.factory.<tool> import <tool>` works. Returns stdout (and the error tail on failure). "
                    "Process the data in code and print only the small final result, never raw rows. No network.",
     "input_schema": {"type": "object", "properties": {"code": {"type": "string", "description": "Full Python source"}},
                      "required": ["code"], "additionalProperties": False}},
]

SYSTEM = ("You answer questions about a CNC plant by writing Python. MCP servers are available as Python modules under "
          "servers/ in your workspace. Explore with list_dir and read_file, read only the wrappers you need, then write "
          "one script with run_python that calls them, does the filtering and arithmetic in code, and prints a small "
          "JSON result. Every number in your answer must come from that output. Answer in the user's language.")


class CodeExec(Approach):
    def __init__(self):
        super().__init__(name="code_exec", label="C. Agent-written code")
        RUNS.mkdir(exist_ok=True)
        tag = run_tag()  # per-instance paths: concurrent runs must not overwrite each other's scripts or logs
        self.audit_path, self.io_path = RUNS / f"audit-code_exec-{tag}.jsonl", RUNS / f"io-code_exec-{tag}.jsonl"
        self.scratch = SCRATCH / tag
        self._n = 0

    def system_prompt(self) -> str:
        return SYSTEM

    def tools(self) -> list[dict[str, Any]]:
        return TOOLS

    def _resolve(self, path: str) -> Path | None:
        p = (WORKSPACE / (path or ".")).resolve()
        ok = p.is_relative_to(WORKSPACE.resolve()) and not p.is_relative_to(SCRATCH.resolve())
        return p if ok else None

    def execute(self, name: str, args: dict[str, Any]) -> ToolOutput:
        if name == "list_dir":
            p = self._resolve(str(args.get("path", ".")))
            if not p or not p.is_dir():
                return ToolOutput(f"Error: {args.get('path')!r} is not a workspace directory", True, "error")
            names = sorted((c.name + "/" if c.is_dir() else c.name) for c in p.iterdir()
                           if not c.name.startswith((".", "__pycache__")))
            return ToolOutput("\n".join(names), False, "dir_listing")
        if name == "read_file":
            p = self._resolve(str(args.get("path", "")))
            if not p or not p.is_file():
                return ToolOutput(f"Error: {args.get('path')!r} is not a workspace file", True, "error")
            rel = p.relative_to(WORKSPACE).as_posix()
            self.loaded.add(rel)
            return ToolOutput(p.read_text(encoding="utf-8"), False, "source_read", rel)
        if name == "run_python":
            code = args.get("code")
            if not isinstance(code, str) or not code.strip():
                return ToolOutput("Error: code must be a non-empty string", True, "error")
            self.scratch.mkdir(parents=True, exist_ok=True)
            self._n += 1
            f = self.scratch / f"agent_{self._n:04d}.py"
            f.write_text(code, encoding="utf-8")
            r = sandbox.run_file(f, [], cwd=WORKSPACE, extra_paths=[WORKSPACE], timeout=TOOL_TIMEOUT_S,
                                 env_extra={"AGENT3_AUDIT_LOG": str(self.audit_path), "AGENT3_IO_LOG": str(self.io_path)})
            text, err = sandbox.format_result(r)
            return ToolOutput(text, err, "script_output")
        return ToolOutput(f"Error: unknown tool {name!r}", True, "error")

    def begin_question(self) -> None:
        super().begin_question()
        self._audit0, self._io0 = audit_lines(self.audit_path), audit_lines(self.io_path)

    def end_question(self) -> dict[str, Any]:
        return offcontext_report(self.io_path, self._io0, self.audit_path, self._audit0,
                                 files=sorted((WORKSPACE / "servers").rglob("*.py")), loaded=self.loaded, base=WORKSPACE,
                                 stayed_out="unread wrapper files, and every tool result the code processed "
                                            "(only its printed output entered the context)")

    # ---------------------------------------------------------------- reference trajectories
    def reference_policy(self, q: dict[str, Any]):
        p, task = q["params"], q["task"]
        yield Calls([("list_dir", {"path": "servers/factory"})])
        needs = {"top_downtime": ["search_records", "downtime_pareto", "late_work_orders", "get_work_orders"],
                 "oee_day": ["machine_oee"], "stock_risk": ["inventory_alerts"],
                 "late_line": ["late_work_orders"]}[task]
        yield Calls([("read_file", {"path": f"servers/factory/{n}.py"}) for n in needs])
        out = yield Calls([("run_python", {"code": agent_code(task, p)})])
        facts = tool_json(out[0])  # a run_python error fails this question instead of crashing the run
        yield Final(compose(task, q["lang"], facts))


def agent_code(task: str, p: dict[str, Any]) -> str:
    """The script a competent agent writes for each task (what it sends in run_python)."""
    if task == "top_downtime":
        src = f"""
        import json
        from servers.factory.search_records import search_records
        from servers.factory.downtime_pareto import downtime_pareto
        from servers.factory.late_work_orders import late_work_orders
        from servers.factory.get_work_orders import get_work_orders

        line_of = {{r["machine_id"]: r["line"] for r in search_records(query="CNC-", table="machines", limit=20)["rows"]}}
        lost = {{m: downtime_pareto(date_from="{p['date_from']}", date_to="{p['date_to']}", machine_id=m, top=1)["total_minutes"]
                for m in line_of}}
        top = sorted(lost, key=lambda m: (-lost[m], m))[:{p['top']}]
        late = late_work_orders(as_of="{p['as_of']}")["late"]["rows"]
        lines = {{}}
        for line in sorted({{line_of[m] for m in top}}):
            orders = get_work_orders(line=line, limit=500)["rows"]
            lines[line] = {{"open": sum(o["status"] != "הושלם" for o in orders),
                           "late": sum(o["line"] == line for o in late)}}
        print(json.dumps({{"as_of": "{p['as_of']}", "top": [{{"machine": m, "minutes": lost[m], "line": line_of[m]}} for m in top],
                          "lines": lines}}, ensure_ascii=False))
        """
    elif task == "oee_day":
        src = f"""
        import json
        from servers.factory.machine_oee import machine_oee

        g = machine_oee(date_from="{p['day']}", date_to="{p['day']}", machine_id="{p['machine']}")["groups"][0]
        f = ("availability", "performance", "quality")
        print(json.dumps({{"machine": "{p['machine']}", "date": "{p['day']}", "oee": g["oee"], **{{k: g[k] for k in f}},
                          "lowest": min(f, key=lambda k: g[k])}}))
        """
    elif task == "stock_risk":
        src = """
        import json
        from servers.factory.inventory_alerts import inventory_alerts

        rows = inventory_alerts()["rows"]
        print(json.dumps({"below_rop": len(rows), "stockout": [
            {"sku": r["sku"], "description": r["description"], "days_of_cover": r["days_of_cover"],
             "lead_time_days": r["lead_time_days"]} for r in rows if r["stockout_before_delivery"]]}, ensure_ascii=False))
        """
    elif task == "late_line":
        src = f"""
        import json
        from servers.factory.late_work_orders import late_work_orders

        late = [o for o in late_work_orders(as_of="{p['as_of']}")["late"]["rows"] if o["line"] == "{p['line']}"]
        worst = None
        if late:
            top = max(o["days_late"] for o in late)
            worst = {{"order_id": sorted(o["order_id"] for o in late if o["days_late"] == top)[0], "days_late": top}}
        print(json.dumps({{"line": "{p['line']}", "as_of": "{p['as_of']}", "late": len(late), "worst": worst}}))
        """
    else:
        raise KeyError(task)
    return textwrap.dedent(src).strip() + "\n"
