r"""Generate workspace/servers/factory/: one thin Python wrapper file per MCP tool.

Copied from agent-internals-lab/lab2-mcp-vs-code/gen_wrappers.py and adapted:
output goes to this approach's workspace, and _client.py logs every tool result
it hands to agent code (AGENT3_IO_LOG) so we can measure what stayed OUT of the
model's context. This is the "MCP server as a code API" pattern from Anthropic's
"Code execution with MCP": the agent lists the directory and reads only the
wrappers it needs, instead of loading every tool definition upfront. Every
wrapper calls the REAL server, so validation, masking and the audit log apply.

    .venv\Scripts\python approaches\code_exec\gen_wrappers.py
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from common.factory import build, mcp_tool_defs  # noqa: E402

WORKSPACE = Path(__file__).resolve().parent / "workspace"
OUT = WORKSPACE / "servers" / "factory"

CLIENT = '''"""In-process connection to the real factory-floor-mcp server.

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
            f.write(json.dumps({"tool": name, "chars": len(text), "text": text}, ensure_ascii=False) + "\\n")
    return json.loads(text)
'''


def py_type(schema: dict) -> str:
    if "anyOf" in schema:
        return " | ".join(dict.fromkeys(py_type(s) for s in schema["anyOf"]))
    if "enum" in schema:
        return "str"
    return {"string": "str", "integer": "int", "number": "float", "boolean": "bool", "null": "None",
            "array": "list", "object": "dict"}.get(schema.get("type"), "Any")


def describe(schema: dict) -> str:
    bits = []
    if schema.get("description"):
        bits.append(schema["description"])
    for s in schema.get("anyOf", [schema]):
        if "enum" in s:
            bits.append("one of " + ", ".join(map(str, s["enum"])))
        for k, word in (("minimum", "min"), ("maximum", "max"), ("minLength", "min length"), ("maxLength", "max length")):
            if k in s:
                bits.append(f"{word} {s[k]}")
    return "; ".join(bits)


def wrapper_source(tool: dict) -> str:
    name, props = tool["name"], tool["inputSchema"].get("properties", {})
    required = set(tool["inputSchema"].get("required", []))
    params, arg_docs = [], []
    for p in sorted(props, key=lambda p: p not in required):  # required params first
        s = props[p]
        sig = f"{p}: {py_type(s)}"
        if p not in required:
            sig += f" = {s.get('default')!r}"
        params.append(sig)
        arg_docs.append(f"    {p}: {describe(s) or py_type(s)}")
    desc = textwrap.indent(tool.get("description", "").strip(), "    ")
    args_block = ("\n\n    Args:\n" + "\n".join("    " + a for a in arg_docs)) if arg_docs else ""
    call_args = "{" + ", ".join(f'"{p}": {p}' for p in props) + "}"
    return (f'"""{name}: generated from the MCP server\'s list_tools. Do not edit."""\n\n'
            "from typing import Any\n\nfrom ._client import call\n\n\n"
            f"def {name}({', '.join(params)}) -> dict[str, Any]:\n"
            f'    """\n{desc}{args_block}\n    """\n'
            f"    return call({name!r}, {call_args})\n")


def generate() -> list[Path]:
    server, _ = build()
    defs = mcp_tool_defs(server)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT.parent / "__init__.py").write_text('"""MCP servers exposed as importable code."""\n', encoding="utf-8")
    (OUT / "_client.py").write_text(CLIENT, encoding="utf-8")
    names = [d["name"] for d in defs]
    (OUT / "__init__.py").write_text(
        '"""factory-floor MCP server as a code API. One module per tool:\n\n'
        + "\n".join(f"    {n}" for n in names) + '\n\nImport only what you need, e.g. '
        '`from servers.factory.downtime_pareto import downtime_pareto`.\n"""\n', encoding="utf-8")
    files = []
    for d in defs:
        p = OUT / f"{d['name']}.py"
        p.write_text(wrapper_source(d), encoding="utf-8")
        files.append(p)
    return files


if __name__ == "__main__":
    for f in generate():
        print(f.relative_to(ROOT))
