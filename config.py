"""One place for the model, the loop limits and the price table."""

from __future__ import annotations

import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"          # audit logs and sandbox I/O logs (gitignored)
REPORT = ROOT / "report"


def run_tag() -> str:
    """Unique per harness instance (pid + timestamp), so concurrent runs never share log or scratch files."""
    return f"{os.getpid()}-{time.strftime('%Y%m%d-%H%M%S')}-{time.perf_counter_ns() % 1_000_000:06d}"

MODEL = "claude-opus-5-5"
MAX_TOKENS = 16000            # per request; adaptive thinking shares this budget
MAX_ROUNDS = 12               # hard cap on model calls per question
TOOL_TIMEOUT_S = 60           # per script / agent-code subprocess

# USD per million tokens. Source: the claude-api skill (models.md, prompt-caching.md),
# read on PRICES_AS_OF. Cache writes are 1.25x input for the 5-minute TTL.
# Check https://www.anthropic.com/pricing before trusting a cost number.
PRICES_AS_OF = "2026-11-27"
PRICES_PER_MTOK = {
    "claude-opus-5-5": {"input": 4.00, "output": 20.00, "cache_read": 0.20, "cache_write_5m": 5.00},
}


def cost_usd(input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0,
             model: str = MODEL) -> float:
    """Cost of one or more requests. ``input_tokens`` is the uncached part, as in response.usage."""
    p = PRICES_PER_MTOK[model]
    return (input_tokens * p["input"] + output_tokens * p["output"]
            + cache_read * p["cache_read"] + cache_write * p["cache_write_5m"]) / 1_000_000
