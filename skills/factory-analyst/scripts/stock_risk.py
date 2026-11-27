"""Materials at or below reorder point, and those that run out before a delivery can arrive.

    python scripts/stock_risk.py
"""

from _factory import call, emit

rows = call("inventory_alerts", {})["rows"]
emit({"below_rop": len(rows), "stockout": [
    {"sku": r["sku"], "description": r["description"], "days_of_cover": r["days_of_cover"],
     "lead_time_days": r["lead_time_days"]} for r in rows if r["stockout_before_delivery"]]})
