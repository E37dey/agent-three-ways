# Definitions (read only when the question asks what a term means)

## OEE

OEE = availability x performance x quality. It is computed from summed minutes and
counts, not by averaging percentages.

| Factor | Formula | What a low value means |
|---|---|---|
| Availability | run time / planned time | the machine stood still for part of the planned time (breakdowns, waiting for material, setups) |
| Performance | ideal cycle time x total count / run time | it ran slower than its ideal cycle (slow cycles, micro-stops) |
| Quality | good count / total count | scrap ate into the output |

The weakest factor is the one with the lowest value; it is where to look first.

## Orders

- Open: any status except "הושלם" (completed): פתוח, בייצור, ממתין לחומר, בבדיקת איכות.
- Late: open, and the due date is before the as-of date. Days late = as-of minus due date.

## Downtime

- Unplanned downtime: events not marked as planned ("planned" is not "כן").
  Planned maintenance still reduces run time, so it lowers availability, but it is not "unplanned".
