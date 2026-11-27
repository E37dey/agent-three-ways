"""The real factory-floor-mcp server, in-process.

Adapted from agent-internals-lab/common/factory.py. We never start a subprocess
or network transport for the server: we call the FastMCP object directly
(``server.list_tools()`` / ``server.call_tool()``), which runs the same tool code,
input validation, masking policy and audit log a real MCP client would hit.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from factory_mcp.__main__ import DEFAULT_DATA
from factory_mcp.data import TABLES, ExcelSource
from factory_mcp.governance import AuditLog, Policy
from factory_mcp.server import create_server

DATA_PATH = Path(DEFAULT_DATA)


def utf8_stdout() -> None:
    """Windows consoles default to cp1255/cp1252; Hebrew output needs UTF-8."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


def source() -> ExcelSource:
    return ExcelSource(DATA_PATH)


def tables() -> dict[str, list[dict]]:
    s = source()
    return {n: s.table(n) for n in TABLES}


def build(audit_path: Path | None = None):
    """Return (server, audit) over the bundled sample workbook with the default policy."""
    audit = AuditLog(path=audit_path)
    return create_server(source(), Policy(), audit), audit


def mcp_tool_defs(server) -> list[dict[str, Any]]:
    """Tool definitions exactly as list_tools returns them."""
    return [t.model_dump(mode="json", exclude_none=True) for t in asyncio.run(server.list_tools())]


def api_tools(server) -> list[dict[str, Any]]:
    """list_tools converted to the Messages API shape: name, description, input_schema."""
    return [{"name": t["name"], "description": t.get("description", ""), "input_schema": t["inputSchema"]}
            for t in mcp_tool_defs(server)]


def call_text(server, name: str, args: dict[str, Any]) -> tuple[str, bool]:
    """Call a tool; return (text that enters the model's context, is_error)."""
    try:
        content, _structured = asyncio.run(server.call_tool(name, args))
    except Exception as e:  # FastMCP raises ToolError on validation or tool failure
        return f"Error: {e}", True
    return "".join(getattr(c, "text", "") for c in content), False


def call_json(server, name: str, args: dict[str, Any]) -> Any:
    text, err = call_text(server, name, args)
    if err:
        raise RuntimeError(text)
    return json.loads(text)
