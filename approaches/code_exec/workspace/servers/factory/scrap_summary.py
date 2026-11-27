"""scrap_summary: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def scrap_summary(date_from: str | None = None, date_to: str | None = None, group_by: str = 'reason') -> dict[str, Any]:
    """
    Scrap quantity and scrap rate for a period, grouped by reason, machine or product.

    Args:
        date_from: ISO date YYYY-MM-DD
        date_to: ISO date YYYY-MM-DD
        group_by: one of reason, machine, product
    """
    return call('scrap_summary', {"date_from": date_from, "date_to": date_to, "group_by": group_by})
