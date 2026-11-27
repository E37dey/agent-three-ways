"""Turn task facts into the final answer a competent agent would write.

The offline reference trajectories of all three approaches end with this
function, so their final answers have the same form and the comparison is only
about what entered the context on the way there.
"""

from __future__ import annotations

from typing import Any

FACTOR_HE = {"availability": "זמינות", "performance": "ביצועים", "quality": "איכות"}
MEANING = {
    "availability": ("run time / planned time: the machine was stopped for part of the planned time",
                     "זמן ריצה חלקי זמן מתוכנן: המכונה עמדה בחלק מהזמן המתוכנן"),
    "performance": ("ideal cycle time x parts / run time: it ran slower than its ideal cycle",
                    "זמן מחזור אידיאלי כפול כמות חלקי זמן ריצה: המכונה עבדה לאט מהמחזור האידיאלי"),
    "quality": ("good parts / total parts: scrap ate into the output",
                "חלקים תקינים חלקי סך החלקים: פסולים הורידו את התפוקה"),
}


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def compose(task: str, lang: str, f: dict[str, Any]) -> str:
    he = lang == "he"
    if task == "top_downtime":
        if he:
            ms = "; ".join(f"{m['machine']} (קו {m['line']}) {m['minutes']:,} דקות" for m in f["top"])
            ls = "; ".join(f"קו {k}: {v['open']} פתוחות, מתוכן {v['late']} באיחור" for k, v in f["lines"].items())
            return f"שלוש המכונות עם הכי הרבה השבתה לא מתוכננת: {ms}.\nהזמנות נכון ל-{f['as_of']}: {ls}."
        ms = "; ".join(f"{m['machine']} (line {m['line']}) {m['minutes']:,} min" for m in f["top"])
        ls = "; ".join(f"line {k}: {v['open']} open, of which {v['late']} late" for k, v in f["lines"].items())
        return f"Most unplanned downtime: {ms}.\nWork orders as of {f['as_of']}: {ls}."
    if task == "oee_day":
        lo = f["lowest"]
        if he:
            return (f"ה-OEE של {f['machine']} ב-{f['date']} היה {pct(f['oee'])}: זמינות {pct(f['availability'])}, "
                    f"ביצועים {pct(f['performance'])}, איכות {pct(f['quality'])}.\n"
                    f"הרכיב החלש הוא {FACTOR_HE[lo]} ({pct(f[lo])}). המשמעות: {MEANING[lo][1]}.")
        return (f"OEE of {f['machine']} on {f['date']} was {pct(f['oee'])}: availability {pct(f['availability'])}, "
                f"performance {pct(f['performance'])}, quality {pct(f['quality'])}.\n"
                f"The weakest factor is {lo} ({pct(f[lo])}): {MEANING[lo][0]}.")
    if task == "stock_risk":
        if he:
            items = "; ".join(f"{i['sku']} ({i['description']}): {i['days_of_cover']} ימי כיסוי מול {i['lead_time_days']} ימי אספקה"
                              for i in f["stockout"])
            return f"{f['below_rop']} חומרים בנקודת ההזמנה או מתחתיה. ייגמרו לפני שמשלוח יגיע: {items}."
        items = "; ".join(f"{i['sku']} ({i['description']}): {i['days_of_cover']} days of cover vs {i['lead_time_days']} days lead time"
                          for i in f["stockout"])
        return f"{f['below_rop']} materials are at or below reorder point. Will run out before a delivery: {items}."
    if task == "late_line":
        w = f["worst"]
        if he:
            tail = f" הכי מאחרת: {w['order_id']}, {w['days_late']} ימים." if w else ""
            return f"נכון ל-{f['as_of']} יש בקו {f['line']} {f['late']} הזמנות באיחור.{tail}"
        tail = f" Most late: {w['order_id']}, {w['days_late']} days." if w else ""
        return f"As of {f['as_of']}, line {f['line']} has {f['late']} late work orders.{tail}"
    raise KeyError(task)
