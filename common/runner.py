"""The shared agent loop and its measurements, for every approach and both modes.

One manual tool loop (capped at MAX_ROUNDS model calls). A *driver* produces the
assistant turns:

* ``OfflineDriver`` replays the approach's scripted reference trajectory. No model
  is called; tool calls still run against the REAL tools, and every request's
  input is measured from a ledger of what would be in the context window.
* ``LiveDriver`` calls the Messages API (claude-opus-5-5, adaptive thinking) and
  records ``response.usage``. Only run.py --mode live --i-accept-cost uses it.

A "round" is one model call. Input tokens of a round = everything sent in that
request (system + tools + all messages so far), because the API is stateless.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from approaches.base import Approach, Calls, Final, PolicyError, ToolOutput
from common import tokens
from config import MAX_ROUNDS, MAX_TOKENS, MODEL, cost_usd
from evals.grade import grade


def get(b: Any, k: str, default: Any = None) -> Any:
    """Read a field from a content block that is either a dict (offline) or an SDK object (live)."""
    return b.get(k, default) if isinstance(b, dict) else getattr(b, k, default)


def parse_input(raw: Any) -> dict[str, Any]:
    """Tool input as a dict. The SDK already gives a dict; a string is parsed as JSON."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        val = json.loads(raw)
        if isinstance(val, dict):
            return val
    raise ValueError(f"tool input is not a JSON object: {str(raw)[:200]}")


@dataclass
class Turn:
    blocks: list[Any]
    stop_reason: str
    usage: dict[str, int] | None = None
    latency_s: float = 0.0
    stop_details: Any = None


class OfflineDriver:
    mode = "offline"

    def start(self, approach: Approach, q: dict[str, Any]) -> None:
        self.gen, self.outputs, self.n, self.started = approach.reference_policy(q), None, 0, False

    def next_turn(self, system: str, tools: list[dict], messages: list[dict]) -> Turn:
        action = self.gen.send(self.outputs) if self.started else next(self.gen)
        self.started = True
        if isinstance(action, Final):
            return Turn([{"type": "text", "text": action.text}], "end_turn")
        blocks = []
        for name, args in action.calls:
            self.n += 1
            blocks.append({"type": "tool_use", "id": f"toolu_offline_{self.n:03d}", "name": name, "input": args})
        return Turn(blocks, "tool_use")

    def feed(self, outputs: list[ToolOutput]) -> None:
        self.outputs = outputs


class LiveDriver:
    mode = "live"

    def __init__(self, client: Any):
        self.client = client

    def start(self, approach: Approach, q: dict[str, Any]) -> None:
        pass

    def next_turn(self, system: str, tools: list[dict], messages: list[dict]) -> Turn:
        t0 = time.perf_counter()
        r = self.client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=[{"type": "text", "text": system}],
            tools=tools,
            messages=messages,
            thinking={"type": "adaptive"},
            cache_control={"type": "ephemeral"},  # automatic caching of the growing prefix
        )
        u = r.usage
        usage = {"input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                 "cache_read_input_tokens": u.cache_read_input_tokens or 0,
                 "cache_creation_input_tokens": u.cache_creation_input_tokens or 0}
        return Turn(list(r.content), r.stop_reason, usage, time.perf_counter() - t0, r.stop_details)

    def feed(self, outputs: list[ToolOutput]) -> None:
        pass


def _block_text(b: Any) -> tuple[str, str] | None:
    """(category, text) a content block adds to the context; thinking is not visible offline."""
    t = get(b, "type")
    if t == "tool_use":
        return "model_calls", json.dumps({"name": get(b, "name"), "input": get(b, "input")}, ensure_ascii=False)
    if t == "text":
        return "model_calls", get(b, "text") or ""
    return None


def _breakdown(ledger: list[tuple[str, str]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for cat, text in ledger:
        out[cat] = out.get(cat, 0) + tokens.count(text)
    return out


def run_question(approach: Approach, q: dict[str, Any], driver: Any, max_rounds: int = MAX_ROUNDS) -> dict[str, Any]:
    approach.begin_question()
    system, tools = approach.system_prompt(), approach.tools()
    ledger: list[tuple[str, str]] = [*approach.system_parts(),
                                     ("tool_definitions", json.dumps(tools, ensure_ascii=False)),
                                     ("user", q["text"])]
    messages: list[dict[str, Any]] = [{"role": "user", "content": q["text"]}]
    driver.start(approach, q)
    rounds: list[dict[str, Any]] = []
    final_text, error, stop_details = "", None, None
    tool_time = 0.0

    for n in range(1, max_rounds + 1):
        ctx = _breakdown(ledger)
        try:
            turn = driver.next_turn(system, tools, messages)
        except PolicyError as e:  # the trajectory hit a tool error: FAIL this question, keep the run going
            error = str(e)
            break
        messages.append({"role": "assistant", "content": turn.blocks})
        out_parts = [p for p in (_block_text(b) for b in turn.blocks) if p]
        if turn.usage:  # live: the API's own numbers
            u = turn.usage
            inp = u["input_tokens"] + u["cache_read_input_tokens"] + u["cache_creation_input_tokens"]
            rec = {"input_tokens": inp, "uncached_input": u["input_tokens"], "cache_read": u["cache_read_input_tokens"],
                   "cache_write": u["cache_creation_input_tokens"], "output_tokens": u["output_tokens"]}
        else:  # offline: measured from the ledger
            inp = sum(ctx.values())
            rec = {"input_tokens": inp, "uncached_input": inp, "cache_read": 0, "cache_write": 0,
                   "output_tokens": sum(tokens.count(t) for _, t in out_parts)}
        calls = [b for b in turn.blocks if get(b, "type") == "tool_use"]
        rounds.append({"round": n, **rec, "model_latency_s": round(turn.latency_s, 3), "stop_reason": turn.stop_reason,
                       "calls": [get(b, "name") for b in calls], "context": ctx})

        if turn.stop_reason == "end_turn":
            final_text = "".join(get(b, "text") or "" for b in turn.blocks if get(b, "type") == "text")
            ledger.append(("final", final_text))
            break
        if turn.stop_reason == "pause_turn":
            ledger += out_parts
            continue
        if turn.stop_reason == "refusal":
            stop_details = turn.stop_details
            error = f"refusal ({get(stop_details, 'category') if stop_details else 'no details'})"
            break  # never run tools from a refused turn
        if turn.stop_reason == "max_tokens":
            error = "max_tokens: turn truncated, tools not run"
            break
        if turn.stop_reason != "tool_use" or not calls:
            error = f"unexpected stop_reason {turn.stop_reason!r}"
            break

        ledger += out_parts
        results, outputs = [], []
        t0 = time.perf_counter()
        for b in calls:
            try:
                out = approach.execute(get(b, "name"), parse_input(get(b, "input")))
            except Exception as e:  # bad input or harness bug: tell the model, keep going
                out = ToolOutput(f"Error: {type(e).__name__}: {e}", True, "error")
            outputs.append(out)
            ledger.append(("error" if out.is_error else out.kind, out.text))
            results.append({"type": "tool_result", "tool_use_id": get(b, "id"), "content": out.text,
                            "is_error": out.is_error})
        tool_time += time.perf_counter() - t0
        messages.append({"role": "user", "content": results})
        driver.feed(outputs)
    else:
        error = f"round cap ({max_rounds}) reached without a final answer"

    g = grade(final_text, q["expect"]) if not error else {"passed": False, "checks": []}
    tot = {k: sum(r[k] for r in rounds) for k in ("input_tokens", "uncached_input", "cache_read", "cache_write", "output_tokens")}
    peak = max((r["input_tokens"] for r in rounds), default=0)
    cost = cost_usd(tot["uncached_input"], tot["output_tokens"], tot["cache_read"], tot["cache_write"])
    # Offline only: what the same requests would cost with an ideal prompt cache inside the question
    # (round 1 writes its prefix, every later round reads the previous request and writes the new tail).
    cached = None
    if driver.mode == "offline":
        prev, cr, cw = 0, 0, 0
        for r in rounds:
            cr, cw, prev = cr + prev, cw + (r["input_tokens"] - prev), r["input_tokens"]
        cached = cost_usd(0, tot["output_tokens"], cr, cw)
    return {
        "qid": q["id"], "task": q["task"], "lang": q["lang"], "approach": approach.name, "mode": driver.mode,
        "rounds": len(rounds), "tool_calls": sum(len(r["calls"]) for r in rounds),
        **{f"{k}_total": v for k, v in tot.items()}, "peak_context": peak,
        "final_context": _breakdown(ledger),
        "model_latency_s": round(sum(r["model_latency_s"] for r in rounds), 3), "tool_latency_s": round(tool_time, 3),
        "cost_usd": round(cost, 6), "cost_usd_ideal_cache": round(cached, 6) if cached is not None else None,
        "passed": g["passed"], "checks": g["checks"], "error": error,
        "stop_details": str(stop_details) if stop_details else None,
        "final_answer": final_text, "per_round": rounds, **approach.end_question(),
    }
