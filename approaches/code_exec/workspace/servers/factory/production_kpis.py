"""production_kpis: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def production_kpis(date_from: str | None = None, date_to: str | None = None) -> dict[str, Any]:
    """
    Management summary for a period, compared with the previous period of the same length:
    OEE and its three factors, good and scrap parts, unplanned downtime hours with the top reasons,
    on-time delivery, open late orders and materials below reorder point.

    Args:
        date_from: ISO date YYYY-MM-DD
        date_to: ISO date YYYY-MM-DD
    """
    return call('production_kpis', {"date_from": date_from, "date_to": date_to})
