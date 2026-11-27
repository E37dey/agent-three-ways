# Data notes (read only if a result looks wrong)

- Source: one Excel export with six sheets (machines, production_log, downtime, scrap,
  work_orders, inventory). Sample data covers 2026-07-01 to 2026-09-24.
- 8 machines, CNC-01..CNC-04 on line A and CNC-05..CNC-08 on line B.
- Work-order status is a snapshot taken at export time; "late as of D" uses that snapshot.
- Inventory is a single snapshot (no history), so stock questions have no date.
- Masked by policy: customer, unit prices, unit cost; operators are pseudonyms.
