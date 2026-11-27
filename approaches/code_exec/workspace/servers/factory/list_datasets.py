"""list_datasets: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def list_datasets() -> dict[str, Any]:
    """
    List the available tables with row counts, date coverage and which columns are masked.
    Call this first when you do not know the data.
    """
    return call('list_datasets', {})
