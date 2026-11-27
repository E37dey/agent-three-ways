"""Live mode: refuses without the flag or credentials, and its request shapes match the SDK.

No test here reaches the network. The loop tests run the real anthropic SDK against an
in-memory transport (httpx2.MockTransport) with a dummy key, so the SDK really builds
and serializes each request, and we inspect the JSON it would have sent.
"""

import json

import anthropic
import httpx2

import run
from approaches.mcp_tools.harness import McpTools, audit_lines
from common.runner import LiveDriver, run_question
from evals.make_ground_truth import load


def test_live_refuses_without_flag(capsys):
    assert run.main(["--mode", "live"]) == 2
    assert "--i-accept-cost" in capsys.readouterr().out


def test_live_refuses_without_credentials(monkeypatch, capsys):
    class NoCreds:
        def __init__(self, *a, **k):
            self.messages = self

        def count_tokens(self, **k):
            raise TypeError("Could not resolve authentication method")

        def create(self, **k):  # pragma: no cover - must never be reached
            raise AssertionError("paid call attempted")

    monkeypatch.setattr(anthropic, "Anthropic", NoCreds)
    assert run.main(["--mode", "live", "--i-accept-cost"]) == 3
    assert "no Claude API credentials" in capsys.readouterr().out


def _client(responses, seen):
    def handler(request):
        seen.append(json.loads(request.content))
        body = responses[len(seen) - 1]
        return httpx2.Response(200, json={"id": f"msg_{len(seen)}", "type": "message", "role": "assistant",
                                          "model": "claude-opus-5-5", "stop_sequence": None, **body})
    return anthropic.Anthropic(api_key="dummy-not-a-real-key", max_retries=0,
                               http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))


def usage(i, o):
    return {"input_tokens": i, "output_tokens": o, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}


def test_live_loop_request_shapes_and_tool_round_trip():
    q = next(q for q in load() if q["id"] == "q12")
    seen = []
    client = _client([
        {"content": [{"type": "tool_use", "id": "toolu_A1", "name": "late_work_orders", "input": {"as_of": "2026-09-25"}}],
         "stop_reason": "tool_use", "usage": usage(3000, 60)},
        {"content": [{"type": "text", "text": "As of 2026-09-25 line A has 11 late orders. Most late: WO-26043, 51 days."}],
         "stop_reason": "end_turn", "usage": usage(4500, 40)},
    ], seen)
    r = run_question(McpTools(), q, LiveDriver(client))
    assert r["passed"] and r["rounds"] == 2 and r["input_tokens_total"] == 7500 and r["output_tokens_total"] == 100
    first, second = seen
    assert first["model"] == "claude-opus-5-5" and first["thinking"] == {"type": "adaptive"}
    assert "temperature" not in first and "tool_choice" not in first and "budget_tokens" not in json.dumps(first)
    assert {t["name"] for t in first["tools"]} >= {"machine_oee", "late_work_orders"}
    assert all(set(t) == {"name", "description", "input_schema"} for t in first["tools"])
    assert second["messages"][1]["role"] == "assistant" and second["messages"][1]["content"][0]["id"] == "toolu_A1"
    result = second["messages"][2]["content"][0]
    assert result["type"] == "tool_result" and result["tool_use_id"] == "toolu_A1" and result["is_error"] is False
    assert '"as_of": "2026-09-25"' in result["content"]


def test_live_refusal_stops_without_running_tools():
    q = load()[0]
    a = McpTools()
    before = audit_lines(a.audit_path)
    seen = []
    client = _client([{"content": [{"type": "tool_use", "id": "toolu_R", "name": "inventory_alerts", "input": {}}],
                       "stop_reason": "refusal", "stop_details": {"type": "refusal", "category": "cyber"},
                       "usage": usage(100, 5)}], seen)
    r = run_question(a, q, LiveDriver(client))
    assert not r["passed"] and r["error"].startswith("refusal (cyber)") and len(seen) == 1
    assert audit_lines(a.audit_path) == before
