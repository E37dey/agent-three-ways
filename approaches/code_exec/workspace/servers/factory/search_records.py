"""search_records: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def search_records(query: str, table: str | None = None, limit: int = 20) -> dict[str, Any]:
    """
    Free-text search (substring, case-insensitive) across record fields, for questions like
    'what happened with WO-26017' or 'anything about coolant'. Masked columns are not searched.

    Args:
        query: min length 2; max length 60
        table: Limit the search to one table; one of machines, downtime, scrap, work_orders, inventory
        limit: min 1; max 100
    """
    return call('search_records', {"query": query, "table": table, "limit": limit})
