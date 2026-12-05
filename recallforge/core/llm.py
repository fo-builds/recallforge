"""Model adapter: one chat() entry point with a fallback chain.

Chain: OpenRouter (free models) -> deterministic mock generator.
Every caller must handle a structured response; the mock keeps the whole
pipeline demonstrable with no network at all, so a live demo never breaks.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Optional


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
FREE_MODELS = ["deepseek/deepseek-chat-v3.1:free", "meta-llama/llama-3.3-70b-instruct:free"]


class LlmUnavailable(Exception):
    """Raised when no live provider answers; callers fall back to mock mode."""


def _extract_json(text: str) -> Any:
    """Best-effort JSON extraction from a model response."""
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidate = fence.group(1) if fence else text
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON object in response")
    return json.loads(candidate[start : end + 1])



def _opener():
    """Plain opener first; a proxy fallback covers hosts that require egress via proxy."""
    import urllib.request
    return urllib.request.build_opener()


def _opener_proxy():
    import urllib.request
    proxy = urllib.request.ProxyHandler({'http': 'http://proxy.server:3128', 'https': 'http://proxy.server:3128'})
    return urllib.request.build_opener(proxy)


def chat(system: str, user: str, timeout: float = 30.0) -> tuple[str, str]:
    """Return (raw_text, model_used). Raises LlmUnavailable when all fail."""
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if key:
        last_error = ""
        for model in FREE_MODELS:
            try:
                import urllib.request
                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "temperature": 0.4,
                    "max_tokens": 2048,
                }
                req = urllib.request.Request(
                    OPENROUTER_URL,
                    data=json.dumps(payload).encode(),
                    headers={
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )
                try:
                    with _opener().open(req, timeout=timeout) as resp:
                        text = json.load(resp)["choices"][0]["message"]["content"]
                except Exception:
                    with _opener_proxy().open(req, timeout=timeout) as resp:
                        text = json.load(resp)["choices"][0]["message"]["content"]
                return text, model
            except Exception as exc:  # noqa: PERF203
                last_error = f"{type(exc).__name__}: {exc}"
                continue
        raise LlmUnavailable(last_error or "no provider answered")
    raise LlmUnavailable("OPENROUTER_API_KEY not set")


def chat_json(system: str, user: str, timeout: float = 45.0) -> tuple[Any, str]:
    """chat() parsed as JSON, with one repair retry on malformed output."""
    text, model = chat(system, user, timeout=timeout)
    try:
        return _extract_json(text), model
    except (ValueError, json.JSONDecodeError):
        repair = (
            f"The previous reply was not valid JSON: {text[:800]}\n"
            "Return ONLY the JSON object, no prose, no code fences."
        )
        text, model = chat(system, f"{user}\n\n{repair}", timeout=timeout)
        return _extract_json(text), model
