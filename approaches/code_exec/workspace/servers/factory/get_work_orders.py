"""get_work_orders: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def get_work_orders(status: str | None = None, line: str | None = None, due_from: str | None = None, due_to: str | None = None, product_id: str | None = None, limit: int = 50) -> dict[str, Any]:
    """
    Work orders filtered by status, line, product and due-date range, sorted by due date.
    Customer names and prices are withheld unless the server policy allows confidential data.

    Args:
        status: Order status in Hebrew; one of פתוח, בייצור, ממתין לחומר, בבדיקת איכות, הושלם
        line: Production line; one of A, B
        due_from: ISO date YYYY-MM-DD
        due_to: ISO date YYYY-MM-DD
        product_id: str | None
        limit: min 1; max 500
    """
    return call('get_work_orders', {"status": status, "line": line, "due_from": due_from, "due_to": due_to, "product_id": product_id, "limit": limit})
