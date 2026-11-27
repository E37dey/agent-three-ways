"""Late work orders on one line as of a date, and the most late one.

    python scripts/late_orders.py --line A --as-of 2026-09-25
"""

import argparse

from _factory import call, emit

ap = argparse.ArgumentParser()
ap.add_argument("--line", required=True, choices=["A", "B"])
ap.add_argument("--as-of", required=True)
a = ap.parse_args()

late = [o for o in call("late_work_orders", {"as_of": a.as_of})["late"]["rows"] if o["line"] == a.line]
worst = None
if late:
    top = max(o["days_late"] for o in late)
    worst = {"order_id": sorted(o["order_id"] for o in late if o["days_late"] == top)[0], "days_late": top}
emit({"line": a.line, "as_of": a.as_of, "late": len(late), "worst": worst})
