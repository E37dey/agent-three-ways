"""In-process connection to the real factory-floor-mcp server.

Every generated wrapper calls `call()`. The server applies the same validation,
column masking and audit logging as it would for any MCP client.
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
AUDIT = AuditLog(path=Path(_audit) if _audit else None)
_SERVER = create_server(ExcelSource(DEFAULT_DATA), Policy(), AUDIT)


def call(name: str, args: dict[str, Any]) -> Any:
    content, _ = asyncio.run(_SERVER.call_tool(name, {k: v for k, v in args.items() if v is not None}))
    text = "".join(getattr(c, "text", "") for c in content)
    if _io:  # measurement only: this data reaches the code, not the model
        with open(_io, "a", encoding="utf-8") as f:
            f.write(json.dumps({"tool": name, "chars": len(text), "text": text}, ensure_ascii=False) + "\n")
    return json.loads(text)
