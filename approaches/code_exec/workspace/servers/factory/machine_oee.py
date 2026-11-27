"""machine_oee: generated from the MCP server's list_tools. Do not edit."""

from typing import Any

from ._client import call


def machine_oee(date_from: str | None = None, date_to: str | None = None, machine_id: str | None = None, line: str | None = None, group_by: str = 'machine') -> dict[str, Any]:
    """
    Overall Equipment Effectiveness (OEE = availability x performance x quality) for a period,
    grouped by machine, line, day or shift. Results by machine are sorted worst first.

    Args:
        date_from: ISO date YYYY-MM-DD
        date_to: ISO date YYYY-MM-DD
        machine_id: Machine id, for example CNC-05
        line: Production line; one of A, B
        group_by: one of machine, line, day, shift
    """
    return call('machine_oee', {"date_from": date_from, "date_to": date_to, "machine_id": machine_id, "line": line, "group_by": group_by})
