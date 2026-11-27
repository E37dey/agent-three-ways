---
name: factory-analyst
description: Answers exact numeric questions about the CNC plant's production data (unplanned downtime by machine, OEE of a machine on a day, materials that will run out before the supplier can deliver, late work orders on a line) by running bundled scripts over the factory-floor data. Use when the user asks which machines lost the most downtime, what a machine's OEE was, which materials are at risk, or how many orders are late. Not for editing data or for free-form reports.
---

# Factory analyst

Every number comes from a script. Do not compute from memory and do not read the data files.

## Steps

1. Pick the script that matches the question and run it with `run_script`
   (skill `factory-analyst`). Dates are ISO `YYYY-MM-DD`.

   | Question | Script and arguments |
   |---|---|
   | Top machines by unplanned downtime, plus open/late orders on their lines | `top_downtime.py --from D1 --to D2 --as-of D [--top 3]` |
   | OEE of one machine on one day, with factors | `oee_day.py --machine CNC-03 --date D` |
   | Materials that will run out before a delivery can arrive | `stock_risk.py` |
   | Late orders on one line, and the most late one | `late_orders.py --line A --as-of D` |

2. Each script prints one JSON object. Answer from it in the user's language, in a few
   lines, with every id and number the question asks for.

3. Only if the question asks what a factor or a term means (OEE, availability,
   performance, quality, "open", "late", "unplanned"), read `references/definitions.md`.
   Do not load it otherwise.

## Rules

- If a script fails, show its error line and stop. Do not guess.
- Customer names and prices are masked by the data policy. Never try to recover them.
- If the question does not give an as-of date for orders, ask for it or say which one you used.
