"""Connection from the skill's scripts to the real factory-floor-mcp server (in-process).

Scripts call the server's tools, not the Excel file, so input validation, column
masking and the audit log apply exactly as for any MCP client. Two optional
environment variables set by the harness:
  AGENT3_AUDIT_LOG  server audit log (JSONL)
  AGENT3_IO_LOG     every tool result the script received (data that stays OUT of the model's context)
"""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from factory_mcp.__main__ import DEFAULT_DATA
from factory_mcp.data import ExcelSource
from factory_mcp.governance import AuditLog, Policy
from factory_mcp.server import create_server

_audit = os.environ.get("AGENT3_AUDIT_LOG")
_io = os.environ.get("AGENT3_IO_LOG")
_SERVER = create_server(ExcelSource(DEFAULT_DATA), Policy(), AuditLog(path=Path(_audit) if _audit else None))


def call(name: str, args: dict[str, Any]) -> Any:
    content, _ = asyncio.run(_SERVER.call_tool(name, {k: v for k, v in args.items() if v is not None}))
    text = "".join(getattr(c, "text", "") for c in content)
    if _io:
        with open(_io, "a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": name, "chars": len(text), "text": text}, ensure_ascii=False) + "\n")
    return json.loads(text)


def emit(obj: Any) -> None:
    print(json.dumps(obj, ensure_ascii=False))
