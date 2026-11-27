"""The task family: four manufacturing questions over the factory sample data.

Every task has one ``facts`` shape. Ground truth computes facts directly from the
tables with ``factory_mcp.analytics`` (no server, no masking, no agent); each
approach's reference trajectory derives the same facts from what its tools
returned. The grader then checks the free-text answer, not the facts.

Definitions (stated in every question so there is one right answer):
* unplanned downtime = downtime events with planned != "כן", summed in minutes;
* open order = status is anything but "הושלם" (completed);
* late order = open and due_date earlier than the as-of date.
"""

from __future__ import annotations

from typing import Any

from factory_mcp import analytics as A
from factory_mcp.data import as_date

TASKS = {
    "top_downtime": "Top-N machines by unplanned downtime minutes in a window, plus open and late "
                    "work orders on their production lines as of a date.",
    "oee_day": "OEE of one machine on one day, with its three factors and the weakest factor.",
    "stock_risk": "Materials that will run out before a new delivery can arrive (days of cover < lead time).",
    "late_line": "Late work orders on one production line as of a date, and the most late one.",
}

DONE = A.DONE
FACTORS = ("availability", "performance", "quality")


def top_downtime(t: dict[str, list[dict]], date_from: str, date_to: str, as_of: str, top: int = 3) -> dict[str, Any]:
    s, e, ref = as_date(date_from), as_date(date_to), as_date(as_of)
    line_of = {m["machine_id"]: m["line"] for m in t["machines"]}
    minutes = {m: A.downtime_pareto(t["downtime"], t["machines"], s, e, machine_id=m, top=20)["total_minutes"]
               for m in line_of}
    ranked = sorted(minutes, key=lambda m: (-minutes[m], m))
    if minutes[ranked[top - 1]] == minutes[ranked[top]]:
        raise ValueError(f"tie at rank {top} for {date_from}..{date_to}; pick another window")
    chosen = ranked[:top]
    late = A.late_orders(t["work_orders"], ref)
    lines = {}
    for line in sorted({line_of[m] for m in chosen}):
        lines[line] = {"open": sum(1 for o in t["work_orders"] if o["line"] == line and o["status"] != DONE),
                       "late": sum(1 for o in late if o["line"] == line)}
    return {"top": [{"machine": m, "minutes": minutes[m], "line": line_of[m]} for m in chosen], "lines": lines,
            "date_from": date_from, "date_to": date_to, "as_of": as_of}


def oee_day(t: dict[str, list[dict]], machine: str, day: str) -> dict[str, Any]:
    d = as_date(day)
    g = A.oee_grouped(t["production_log"], t["machines"], d, d, "machine", machine_id=machine)
    if not g:
        raise ValueError(f"no production for {machine} on {day}")
    g = g[0]
    return {"machine": machine, "date": day, "oee": g["oee"], **{f: g[f] for f in FACTORS},
            "lowest": min(FACTORS, key=lambda f: g[f])}


def stock_risk(t: dict[str, list[dict]]) -> dict[str, Any]:
    alerts = A.inventory_alerts(t["inventory"])
    return {"below_rop": len(alerts),
            "stockout": [{"sku": i["sku"], "description": i["description"], "days_of_cover": i["days_of_cover"],
                          "lead_time_days": int(i["lead_time_days"])} for i in alerts if i["stockout_before_delivery"]]}


def late_line(t: dict[str, list[dict]], line: str, as_of: str) -> dict[str, Any]:
    late = [o for o in A.late_orders(t["work_orders"], as_date(as_of)) if o["line"] == line]
    worst = None
    if late:
        top = max(o["days_late"] for o in late)
        tied = sorted(o["order_id"] for o in late if o["days_late"] == top)
        worst = {"order_id": tied[0], "days_late": top, "tied": len(tied)}
    return {"line": line, "as_of": as_of, "late": len(late), "worst": worst}


SOLVERS = {"top_downtime": top_downtime, "oee_day": oee_day, "stock_risk": stock_risk, "late_line": late_line}


def solve(t: dict[str, list[dict]], task: str, params: dict[str, Any]) -> dict[str, Any]:
    return SOLVERS[task](t, **params)
