"""Top machines by unplanned downtime minutes, plus open and late orders on their lines.

    python scripts/top_downtime.py --from 2026-08-01 --to 2026-08-31 --as-of 2026-09-25 [--top 3]
"""

import argparse

from _factory import call, emit

ap = argparse.ArgumentParser()
ap.add_argument("--from", dest="date_from", required=True)
ap.add_argument("--to", dest="date_to", required=True)
ap.add_argument("--as-of", required=True)
ap.add_argument("--top", type=int, default=3)
a = ap.parse_args()

line_of = {r["machine_id"]: r["line"] for r in call("search_records", {"query": "CNC-", "table": "machines", "limit": 20})["rows"]}
lost = {m: call("downtime_pareto", {"date_from": a.date_from, "date_to": a.date_to, "machine_id": m, "top": 1})["total_minutes"]
        for m in line_of}
top = sorted(lost, key=lambda m: (-lost[m], m))[:a.top]
late = call("late_work_orders", {"as_of": a.as_of})["late"]["rows"]
lines = {}
for line in sorted({line_of[m] for m in top}):
    orders = call("get_work_orders", {"line": line, "limit": 500})["rows"]
    lines[line] = {"open": sum(o["status"] != "הושלם" for o in orders), "late": sum(o["line"] == line for o in late)}
emit({"period": [a.date_from, a.date_to], "as_of": a.as_of, "unplanned_only": True,
      "top": [{"machine": m, "minutes": lost[m], "line": line_of[m]} for m in top], "lines": lines})
