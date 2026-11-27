"""Approach B: an Agent Skill with progressive disclosure, made observable.

Level 1: the system prompt lists only each skill's ``name`` and ``description``
         from the SKILL.md frontmatter.
Level 2: the model calls ``read_file`` on SKILL.md when the skill is relevant.
Level 3: the model reads ``references/*`` only when SKILL.md tells it to, and runs
         ``scripts/*`` with ``run_script``. Script source never enters the context;
         only its stdout does.

This mirrors how Claude Code / the Agent SDK load skills, but with plain tools so
every load is a visible tool call we can count.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from approaches.base import Approach, Calls, Final, ToolOutput, tool_json
from approaches.mcp_tools.harness import audit_lines
from common import sandbox, tokens
from config import ROOT, RUNS, TOOL_TIMEOUT_S, run_tag
from tasks.compose import compose

SKILLS = ROOT / "skills"
SCRIPT_RE = re.compile(r"^[a-z][a-z0-9_]*\.py$")

TOOLS = [
    {"name": "read_file",
     "description": "Read a text file under skills/ (for example skills/factory-analyst/SKILL.md). Call it to load a "
                    "skill's instructions when the skill matches the request, and to read a reference file only when "
                    "the skill's instructions say to.",
     "input_schema": {"type": "object", "properties": {"path": {"type": "string", "description": "Path relative to the "
                      "workspace root, starting with skills/"}}, "required": ["path"], "additionalProperties": False}},
    {"name": "run_script",
     "description": "Run a Python script from skills/<skill>/scripts/ and return its stdout. Use the script and arguments "
                    "the skill's SKILL.md names. You do not see the script's source, only what it prints.",
     "input_schema": {"type": "object", "properties": {
         "skill": {"type": "string", "description": "Skill name, for example factory-analyst"},
         "script": {"type": "string", "description": "File name in the skill's scripts/ folder, for example top_downtime.py"},
         "args": {"type": "array", "items": {"type": "string"}, "description": "Command-line arguments"}},
         "required": ["skill", "script"], "additionalProperties": False}},
]


def frontmatter(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return yaml.safe_load(m.group(1)) if m else {}


class SkillApproach(Approach):
    def __init__(self):
        super().__init__(name="skill", label="B. Agent Skill")
        self.skills = {d.name: frontmatter(d / "SKILL.md") for d in sorted(SKILLS.iterdir()) if (d / "SKILL.md").exists()}
        RUNS.mkdir(exist_ok=True)
        tag = run_tag()
        self.audit_path, self.io_path = RUNS / f"audit-skill-{tag}.jsonl", RUNS / f"io-skill-{tag}.jsonl"

    def _base(self) -> str:
        return ("You answer questions about a CNC plant. You have Agent Skills: folders of instructions and scripts. "
                "When a skill matches the request, first read its SKILL.md with read_file, then follow it. "
                "Every number in your answer must come from a script's output. Answer in the user's language.")

    def _metadata(self) -> str:
        return "Available skills:\n" + "\n".join(f"- {n}: {m.get('description', '')} (skills/{n}/SKILL.md)"
                                                   for n, m in self.skills.items())

    def system_prompt(self) -> str:
        return f"{self._base()}\n\n{self._metadata()}"

    def system_parts(self) -> list[tuple[str, str]]:
        return [("system", self._base()), ("skill_metadata", self._metadata())]

    def tools(self) -> list[dict[str, Any]]:
        return TOOLS

    def execute(self, name: str, args: dict[str, Any]) -> ToolOutput:
        if name == "read_file":
            p = (ROOT / str(args.get("path", ""))).resolve()
            if not p.is_relative_to(SKILLS.resolve()) or not p.is_file():
                return ToolOutput(f"Error: {args.get('path')!r} is not a file under skills/", True, "error")
            rel = p.relative_to(ROOT).as_posix()
            self.loaded.add(rel)
            kind = "skill_body" if p.name == "SKILL.md" else "skill_reference" if "/references/" in rel else "source_read"
            return ToolOutput(p.read_text(encoding="utf-8"), False, kind, rel)
        if name == "run_script":
            skill, script, argv = str(args.get("skill", "")), str(args.get("script", "")), args.get("args") or []
            if skill not in self.skills:
                return ToolOutput(f"Error: unknown skill {skill!r}", True, "error")
            sdir = SKILLS / skill / "scripts"
            if not SCRIPT_RE.match(script) or not (sdir / script).is_file():
                return ToolOutput(f"Error: no script {script!r} in skills/{skill}/scripts/", True, "error")
            if not isinstance(argv, list) or any(not isinstance(a, str) or len(a) > 100 or "\n" in a for a in argv):
                return ToolOutput("Error: args must be a list of short strings", True, "error")
            r = sandbox.run_file(sdir / script, argv, cwd=SKILLS / skill, extra_paths=[sdir], timeout=TOOL_TIMEOUT_S,
                                 env_extra={"AGENT3_AUDIT_LOG": str(self.audit_path), "AGENT3_IO_LOG": str(self.io_path)})
            text, err = sandbox.format_result(r)
            return ToolOutput(text, err, "script_output")
        return ToolOutput(f"Error: unknown tool {name!r}", True, "error")

    def begin_question(self) -> None:
        super().begin_question()
        self._audit0, self._io0 = audit_lines(self.audit_path), audit_lines(self.io_path)

    def end_question(self) -> dict[str, Any]:
        return offcontext_report(self.io_path, self._io0, self.audit_path, self._audit0,
                                 files=[p for p in SKILLS.rglob("*") if p.is_file() and p.suffix in (".md", ".py")],
                                 loaded=self.loaded, base=ROOT,
                                 stayed_out="script source, unread references, and the raw tool results the scripts consumed")

    # ---------------------------------------------------------------- reference trajectories
    def reference_policy(self, q: dict[str, Any]):
        p, task = q["params"], q["task"]
        yield Calls([("read_file", {"path": "skills/factory-analyst/SKILL.md"})])
        script, argv = {
            "top_downtime": ("top_downtime.py", ["--from", p.get("date_from", ""), "--to", p.get("date_to", ""),
                                                 "--as-of", p.get("as_of", ""), "--top", str(p.get("top", 3))]),
            "oee_day": ("oee_day.py", ["--machine", p.get("machine", ""), "--date", p.get("day", "")]),
            "stock_risk": ("stock_risk.py", []),
            "late_line": ("late_orders.py", ["--line", p.get("line", ""), "--as-of", p.get("as_of", "")]),
        }[task]
        calls = [("run_script", {"skill": "factory-analyst", "script": script, "args": argv})]
        asks_meaning = task == "oee_day" and any(w in q["text"] for w in ("mean", "משמעות"))
        if asks_meaning:  # SKILL.md step 3: load the reference only when a definition is asked for
            calls.append(("read_file", {"path": "skills/factory-analyst/references/definitions.md"}))
        out = yield Calls(calls)
        facts = tool_json(out[0])
        yield Final(compose(task, q["lang"], facts))


def offcontext_report(io_path: Path, io0: int, audit_path: Path, audit0: int, files: list[Path], loaded: set[str],
                      base: Path, stayed_out: str) -> dict[str, Any]:
    """What was available or processed but never entered the model's context."""
    consumed = []
    if io_path.exists():
        consumed = [json.loads(line)["text"] for line in io_path.read_text(encoding="utf-8").splitlines()[io0:]]
    unloaded = [f for f in files if f.relative_to(base).as_posix() not in loaded]
    return {"audited_calls": audit_lines(audit_path) - audit0,
            "offcontext_tokens": sum(tokens.count(t) for t in consumed),
            "offcontext_tool_results": len(consumed),
            "unloaded_tokens": sum(tokens.count(f.read_text(encoding="utf-8")) for f in unloaded),
            "unloaded_files": len(unloaded), "loaded_files": sorted(loaded), "stayed_out": stayed_out}
