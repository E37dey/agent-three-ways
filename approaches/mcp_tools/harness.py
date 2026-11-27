"""Approach A: MCP tools, direct tool calling.

What the model gets: the server's instructions in the system prompt and all 10
tool definitions from ``list_tools()`` in every request. Each tool call runs
in-process through ``server.call_tool`` (validation, masking, audit), and the
full JSON result goes back into the context.
"""

from __future__ import annotations

import json
from typing import Any

from approaches.base import Approach, Calls, Final, ToolOutput
from common.factory import api_tools, build, call_text
from config import RUNS
from factory_mcp.server import INSTRUCTIONS
from tasks.compose import compose
from tasks.family import FACTORS

RULES = ("Answer the user's question with the tools. Every number in your answer must come from a tool result; "
         "do not estimate. Answer in the user's language, in a few lines, and include the ids and numbers asked for.")


def audit_lines(path) -> int:
    return sum(1 for _ in path.open(encoding="utf-8")) if path.exists() else 0


class McpTools(Approach):
    def __init__(self):
        super().__init__(name="mcp_tools", label="A. MCP tools")
        self.audit_path = RUNS / "audit-mcp_tools.jsonl"
        RUNS.mkdir(exist_ok=True)
        self.server, self.audit = build(self.audit_path)
        self._tools = api_tools(self.server)
        self._names = {t["name"] for t in self._tools}

    def system_prompt(self) -> str:
        return f"{INSTRUCTIONS}\n\n{RULES}"

    def tools(self) -> list[dict[str, Any]]:
        return self._tools

    def execute(self, name: str, args: dict[str, Any]) -> ToolOutput:
        if name not in self._names:
            return ToolOutput(f"Error: unknown tool {name!r}", True, "error")
        text, err = call_text(self.server, name, args)
        return ToolOutput(text, err, "mcp_result")

    def begin_question(self) -> None:
        super().begin_question()
        self._audit0 = audit_lines(self.audit_path)

    def end_question(self) -> dict[str, Any]:
        return {"audited_calls": audit_lines(self.audit_path) - self._audit0, "offcontext_tokens": 0,
                "unloaded_tokens": 0,
                "stayed_out": "raw table rows (aggregated server-side); every tool result enters the context"}

    # ---------------------------------------------------------------- reference trajectories
    def reference_policy(self, q: dict[str, Any]):
        p, task = q["params"], q["task"]
        j = lambda o: json.loads(o.text)  # noqa: E731
        if task == "top_downtime":
            out = yield Calls([("search_records", {"query": "CNC-", "table": "machines", "limit": 20})])
            line_of = {r["machine_id"]: r["line"] for r in j(out[0])["rows"]}
            out = yield Calls([("downtime_pareto", {"date_from": p["date_from"], "date_to": p["date_to"],
                                                    "machine_id": m, "top": 1}) for m in line_of])
            lost = {m: j(o)["total_minutes"] for m, o in zip(line_of, out)}
            top = sorted(lost, key=lambda m: (-lost[m], m))[:p["top"]]
            lines = sorted({line_of[m] for m in top})
            out = yield Calls([("late_work_orders", {"as_of": p["as_of"]})]
                              + [("get_work_orders", {"line": ln, "limit": 500}) for ln in lines])
            late = j(out[0])["late"]["rows"]
            counts = {ln: {"open": sum(o["status"] != "הושלם" for o in j(res)["rows"]),
                           "late": sum(o["line"] == ln for o in late)} for ln, res in zip(lines, out[1:])}
            facts = {"top": [{"machine": m, "minutes": lost[m], "line": line_of[m]} for m in top],
                     "lines": counts, "as_of": p["as_of"]}
        elif task == "oee_day":
            out = yield Calls([("machine_oee", {"date_from": p["day"], "date_to": p["day"], "machine_id": p["machine"]})])
            g = j(out[0])["groups"][0]
            facts = {"machine": p["machine"], "date": p["day"], "oee": g["oee"], **{f: g[f] for f in FACTORS},
                     "lowest": min(FACTORS, key=lambda f: g[f])}
        elif task == "stock_risk":
            out = yield Calls([("inventory_alerts", {})])
            rows = j(out[0])["rows"]
            facts = {"below_rop": len(rows), "stockout": [
                {"sku": r["sku"], "description": r["description"], "days_of_cover": r["days_of_cover"],
                 "lead_time_days": r["lead_time_days"]} for r in rows if r["stockout_before_delivery"]]}
        elif task == "late_line":
            out = yield Calls([("late_work_orders", {"as_of": p["as_of"]})])
            late = [o for o in j(out[0])["late"]["rows"] if o["line"] == p["line"]]
            worst = None
            if late:
                top = max(o["days_late"] for o in late)
                worst = {"order_id": sorted(o["order_id"] for o in late if o["days_late"] == top)[0], "days_late": top}
            facts = {"line": p["line"], "as_of": p["as_of"], "late": len(late), "worst": worst}
        else:
            raise KeyError(task)
        yield Final(compose(task, q["lang"], facts))
