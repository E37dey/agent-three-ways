"""downtime_pareto: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def downtime_pareto(date_from: str | None = None, date_to: str | None = None, machine_id: str | None = None, line: str | None = None, include_planned: bool = False, top: int = 10) -> dict[str, Any]:
    """
    Downtime by reason, largest first, with share and cumulative share (Pareto). `vital_few` lists the
    reasons that make up the first 80% of lost minutes. Planned maintenance is excluded unless asked.

    Args:
        date_from: ISO date YYYY-MM-DD
        date_to: ISO date YYYY-MM-DD
        machine_id: Machine id, for example CNC-05
        line: Production line; one of A, B
        include_planned: bool
        top: min 1; max 20
    """
    return call('downtime_pareto', {"date_from": date_from, "date_to": date_to, "machine_id": machine_id, "line": line, "include_planned": include_planned, "top": top})
