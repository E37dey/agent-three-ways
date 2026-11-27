"""OEE of one machine on one day, its three factors and the weakest factor.

    python scripts/oee_day.py --machine CNC-03 --date 2026-09-15
"""

import argparse

from _factory import call, emit

ap = argparse.ArgumentParser()
ap.add_argument("--machine", required=True)
ap.add_argument("--date", required=True)
a = ap.parse_args()

g = call("machine_oee", {"date_from": a.date, "date_to": a.date, "machine_id": a.machine})["groups"][0]
factors = ("availability", "performance", "quality")
emit({"machine": a.machine, "date": a.date, "oee": g["oee"], **{f: g[f] for f in factors},
      "lowest": min(factors, key=lambda f: g[f])})
