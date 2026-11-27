"""late_work_orders: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def late_work_orders(as_of: str | None = None, horizon_days: int = 7) -> dict[str, Any]:
    """
    Orders past their due date and not completed (most late first), plus orders due within
    `horizon_days` that have not started or are waiting for material. Default as_of: the day after the
    last production record.

    Args:
        as_of: ISO date YYYY-MM-DD
        horizon_days: min 1; max 60
    """
    return call('late_work_orders', {"as_of": as_of, "horizon_days": horizon_days})
