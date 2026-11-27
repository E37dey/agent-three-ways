"""inventory_alerts: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def inventory_alerts() -> dict[str, Any]:
    """
    Materials at or below their reorder point, with days of cover, whether they will run out before a new
    delivery can arrive (lead time), and a suggested order quantity. Most urgent first.
    """
    return call('inventory_alerts', {})
