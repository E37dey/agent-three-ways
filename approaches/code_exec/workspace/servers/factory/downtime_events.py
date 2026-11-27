"""downtime_events: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def downtime_events(date_from: str | None = None, date_to: str | None = None, machine_id: str | None = None, reason: str | None = None, limit: int = 50) -> dict[str, Any]:
    """
    Individual downtime events (newest first) for drill-down after downtime_pareto.
    Operator names are pseudonymized by policy.

    Args:
        date_from: ISO date YYYY-MM-DD
        date_to: ISO date YYYY-MM-DD
        machine_id: Machine id, for example CNC-05
        reason: max length 60
        limit: min 1; max 500
    """
    return call('downtime_events', {"date_from": date_from, "date_to": date_to, "machine_id": machine_id, "reason": reason, "limit": limit})
