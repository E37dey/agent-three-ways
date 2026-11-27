"""What every approach provides to the shared runner."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Generator

# Context categories used in the report and the chart.
CATEGORIES = {
    "system": "system prompt",
    "skill_metadata": "skill metadata (level 1)",
    "tool_definitions": "tool definitions",
    "user": "user question",
    "model_calls": "model tool calls (incl. agent code)",
    "mcp_result": "MCP tool results (JSON)",
    "skill_body": "SKILL.md body (level 2)",
    "skill_reference": "skill references (level 3)",
    "script_output": "script / code stdout",
    "dir_listing": "directory listings",
    "source_read": "source files read (wrappers / scripts)",
    "error": "tool errors",
    "final": "final answer",
}


@dataclass
class ToolOutput:
    text: str
    is_error: bool = False
    kind: str = "mcp_result"      # one of CATEGORIES
    path: str | None = None       # file that was loaded, for the "what stayed out" accounting


class PolicyError(Exception):
    """A reference trajectory cannot continue (a tool failed or printed something unusable).

    The runner records it as a FAIL for that question and moves on to the next one."""


def tool_json(out: ToolOutput) -> Any:
    """Parse a tool result the reference policy needs, or raise PolicyError instead of crashing the run."""
    if out.is_error:
        raise PolicyError(f"tool error: {out.text.strip()[:300]}")
    try:
        return json.loads(out.text)
    except ValueError as e:
        raise PolicyError(f"tool output is not JSON ({e}): {out.text.strip()[:300]}") from None


@dataclass
class Calls:
    calls: list[tuple[str, dict[str, Any]]]


@dataclass
class Final:
    text: str


Policy = Generator["Calls | Final", "list[ToolOutput]", None]


@dataclass
class Approach:
    name: str = ""
    label: str = ""
    loaded: set[str] = field(default_factory=set)

    def system_prompt(self) -> str: ...

    def system_parts(self) -> list[tuple[str, str]]:
        """System prompt split into (category, text) for the context ledger."""
        return [("system", self.system_prompt())]

    def tools(self) -> list[dict[str, Any]]: ...

    def execute(self, name: str, args: dict[str, Any]) -> ToolOutput: ...

    def reference_policy(self, q: dict[str, Any]) -> Policy: ...

    def begin_question(self) -> None:
        self.loaded = set()

    def end_question(self) -> dict[str, Any]:
        """Extra measurements after a question: what stayed out of context, audit counts."""
        return {}
