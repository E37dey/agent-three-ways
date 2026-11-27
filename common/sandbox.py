"""Run a Python file in a child process with a timeout. NOT a security sandbox.

What it does (best effort):
* fresh interpreter in isolated mode (``-I``: no user site, no PYTHON* env vars,
  no current directory on sys.path), UTF-8 I/O;
* working directory fixed to the approach's folder;
* environment reduced to an allowlist, so API keys and other secrets of the
  parent process are NOT passed to agent code;
* outbound network blocked by monkeypatching ``socket`` (see _bootstrap.py);
* wall-clock timeout, output truncated.

What it does NOT do: agent code can still read and write any file the user can,
spawn processes, use ctypes, or undo the socket patch. Production needs a real
isolation boundary, for example anthropics/sandbox-runtime (OS-level filesystem
and network policy), a container/VM, E2B, or Anthropic's server-side code
execution tool.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

BOOTSTRAP = Path(__file__).with_name("_bootstrap.py")
# Only what Windows/Python need to start. Never ANTHROPIC_*, tokens or keys.
ENV_ALLOW = ("SYSTEMROOT", "WINDIR", "PATH", "PATHEXT", "TEMP", "TMP", "COMSPEC", "NUMBER_OF_PROCESSORS")
MAX_OUTPUT = 20_000


@dataclass
class RunResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool


def child_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {k: os.environ[k] for k in ENV_ALLOW if k in os.environ}
    env.update(extra or {})
    return env


def run_file(target: Path, args: list[str], cwd: Path, extra_paths: list[Path], timeout: float,
             env_extra: dict[str, str] | None = None) -> RunResult:
    cmd = [sys.executable, "-I", "-X", "utf8", str(BOOTSTRAP)]
    for p in extra_paths:
        cmd += ["--path", str(p)]
    cmd += ["--", str(target), *args]
    try:
        p = subprocess.run(cmd, cwd=cwd, env=child_env(env_extra), capture_output=True, timeout=timeout,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        return RunResult(p.returncode, p.stdout[:MAX_OUTPUT], p.stderr[-4000:], False)
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return RunResult(-1, out[:MAX_OUTPUT], f"timed out after {timeout}s", True)


def format_result(r: RunResult) -> tuple[str, bool]:
    """What the model sees from a run: stdout, plus a short error tail when it failed."""
    if r.returncode == 0:
        return r.stdout.strip() or "(no output)", False
    tail = "\n".join(r.stderr.strip().splitlines()[-8:])
    return f"exit code {r.returncode}\n{r.stdout.strip()}\n{tail}".strip(), True
