"""Token counting.

Copied from agent-internals-lab/common/tokens.py and adapted: the cache lives in
runs/, and callers can force estimate mode (tests and ``--tokens estimate``) so
no network call is ever attempted.

Primary path: ``client.messages.count_tokens`` from the ``anthropic`` SDK. It is a
free endpoint (no generation). We never use tiktoken: it is OpenAI's tokenizer.

Fallback: without API credentials (or network) we use an ESTIMATE of
``len(text) / 3.5`` and every formatted number gets a ``~`` prefix. The estimate
is rough, and for Hebrew text it usually undercounts.

Credentials are never read, printed or logged here: the SDK resolves them itself.
"""

from __future__ import annotations

import hashlib
import json
import sys

from config import MODEL, RUNS

CACHE_PATH = RUNS / ".token_cache.json"
ESTIMATE_LABEL = "~ estimate (len/3.5, no API credentials)"
API_LABEL = f"API-counted (messages.count_tokens, {MODEL})"

_state: dict = {"mode": None, "client": None, "overhead": 0}
_cache: dict[str, int] = {}


def force_estimate() -> None:
    """Never touch the network; use len/3.5 for every count."""
    _state["mode"] = "estimate"


def _load_cache() -> None:
    if not _cache and CACHE_PATH.exists():
        try:
            _cache.update(json.loads(CACHE_PATH.read_text(encoding="utf-8")))
        except Exception:
            pass


def _save_cache() -> None:
    CACHE_PATH.parent.mkdir(exist_ok=True)
    CACHE_PATH.write_text(json.dumps(_cache), encoding="utf-8")


def _api_count(text: str) -> int:
    r = _state["client"].messages.count_tokens(model=MODEL, messages=[{"role": "user", "content": text}])
    return r.input_tokens


def _init() -> None:
    if _state["mode"]:
        return
    try:
        import anthropic

        _state["client"] = anthropic.Anthropic(max_retries=0)
        # A one-word message measures the fixed per-request overhead, which we
        # subtract so a count reflects only the text itself.
        _state["overhead"] = max(0, _api_count("a") - 1)
        _state["mode"] = "api"
    except Exception as e:  # no credentials -> TypeError in the SDK; auth/network -> APIError
        _state["mode"] = "estimate"
        print(f"[tokens] count_tokens unavailable ({type(e).__name__}); using len/3.5 estimates.", file=sys.stderr)


def mode() -> str:
    _init()
    return _state["mode"]


def is_estimate() -> bool:
    return mode() == "estimate"


def label() -> str:
    return ESTIMATE_LABEL if is_estimate() else API_LABEL


def estimate(text: str) -> int:
    return round(len(text) / 3.5)


def count(text: str) -> int:
    """Tokens for ``text`` as one user message (API) or the len/3.5 estimate."""
    _init()
    if not text:
        return 0
    if _state["mode"] == "estimate":
        return estimate(text)
    _load_cache()
    key = hashlib.sha256(f"{MODEL}\n{text}".encode("utf-8")).hexdigest()
    if key not in _cache:
        try:
            _cache[key] = max(0, _api_count(text) - _state["overhead"])
            _save_cache()
        except Exception as e:
            _state["mode"] = "estimate"
            print(f"[tokens] API failed mid-run ({type(e).__name__}); switching to estimates.", file=sys.stderr)
            return estimate(text)
    return _cache[key]


def fmt(n: int | float) -> str:
    s = f"{round(n):,}"
    return f"~{s}" if is_estimate() else s
