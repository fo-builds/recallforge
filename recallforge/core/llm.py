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


def _post_chat(url: str, key: str, model: str, system: str, user: str, timeout: float, max_tokens: int) -> str:
    import urllib.request
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.4,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        },
        method="POST",
    )
    try:
        opener = _opener()
    except Exception:
        opener = _opener_proxy()
    try:
        with opener.open(req, timeout=timeout) as resp:
            return json.load(resp)["choices"][0]["message"]["content"]
    except Exception:
        proxy = urllib.request.ProxyHandler({'http': 'http://proxy.server:3128', 'https': 'http://proxy.server:3128'})
        with urllib.request.build_opener(proxy).open(req, timeout=timeout) as resp:
            return json.load(resp)["choices"][0]["message"]["content"]


def _providers() -> list[tuple[str, str, list[str]]]:
    """Ordered provider chain: (base_url, api_key, models)."""
    chain: list[tuple[str, str, list[str]]] = []
    or_key = os.environ.get("OPENROUTER_API_KEY", "")
    if or_key:
        chain.append((OPENROUTER_URL, or_key, FREE_MODELS))
    base = os.environ.get("LLM_BASE_URL", "")
    key = os.environ.get("LLM_API_KEY", "")
    if base and key:
        models = [m.strip() for m in os.environ.get("LLM_MODELS", "").split(",") if m.strip()]
        chain.append((base.rstrip('/') + "/chat/completions", key, models or ["gpt-4o-mini"]))
    return chain


def chat(system: str, user: str, timeout: float = 30.0) -> tuple[str, str]:
    """Return (raw_text, model_used). Raises LlmUnavailable when all fail."""
    last_error = ""
    for base_url, key, models in _providers():
        for model in models:
            try:
                text = _post_chat(base_url, key, model, system, user, timeout, 4096)
                return text, model
            except Exception as exc:  # noqa: PERF203
                last_error = f"{type(exc).__name__}: {exc}"
                continue
    raise LlmUnavailable(last_error or "no provider answered")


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
