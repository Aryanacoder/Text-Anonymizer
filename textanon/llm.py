"""The language model that reads names in context -- bring your own.

    TEXTANON_LLM_PROVIDER   openai     any OpenAI-compatible endpoint: Ollama, vLLM, LM Studio,
                                     llama.cpp server, LocalAI, OpenAI ... (default)
                          anthropic  Claude, through the official Anthropic SDK
                          none       no model: patterns only (phone, e-mail, addresses,
                                     companies, honorific names ...)
    TEXTANON_LLM_URL        base URL for "openai"     (default http://127.0.0.1:11434/v1 = Ollama)
    TEXTANON_LLM_MODEL      model name                (default qwen2.5:14b, or claude-opus-5-5)
    TEXTANON_LLM_API_KEY    key, if the endpoint wants one (Claude: or ANTHROPIC_API_KEY)
    TEXTANON_LLM_EFFORT     Claude only: low | medium | high ... (default: the model's own)

Documents are sent to whatever endpoint you configure. For confidential files use a model
on your own machine (Ollama / vLLM); a cloud API sees every page you mask.
"""

from __future__ import annotations

import json
import os
import re

PROVIDER = (os.environ.get("TEXTANON_LLM_PROVIDER") or "openai").strip().lower()
URL = os.environ.get("TEXTANON_LLM_URL") or "http://127.0.0.1:11434/v1"
MODEL = os.environ.get("TEXTANON_LLM_MODEL") or ("claude-opus-5-5" if PROVIDER == "anthropic" else "qwen2.5:14b")
API_KEY = os.environ.get("TEXTANON_LLM_API_KEY", "")
EFFORT = os.environ.get("TEXTANON_LLM_EFFORT", "")
TIMEOUT = float(os.environ.get("TEXTANON_LLM_TIMEOUT", "180"))

_client = None
_json_mode = True          # switched off once if the endpoint rejects response_format


def enabled() -> bool:
    return PROVIDER not in ("none", "off", "")


def describe() -> dict:
    """What is configured (no secrets), for /api/health and the CLI."""
    return {"provider": PROVIDER, "model": MODEL if enabled() else None,
            "url": URL if PROVIDER == "openai" else None}


def parse_json(text: str) -> dict:
    """The first JSON object in a reply (models sometimes wrap it in prose or ``` fences)."""
    text = (text or "").strip()
    try:
        out = json.loads(text)
        return out if isinstance(out, dict) else {}
    except ValueError:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {}
    try:
        out = json.loads(m.group(0))
        return out if isinstance(out, dict) else {}
    except ValueError:
        return {}


def complete_json(system: str, user: str, max_tokens: int = 1200) -> dict:
    """Ask the configured model; return its JSON answer as a dict ({} if it gave none)."""
    if PROVIDER == "anthropic":
        return parse_json(_claude(system, user))
    if PROVIDER == "openai":
        return parse_json(_openai(system, user, max_tokens))
    return {}


def _openai(system: str, user: str, max_tokens: int) -> str:
    global _client, _json_mode
    from openai import BadRequestError, OpenAI
    if _client is None:
        _client = OpenAI(base_url=URL, api_key=API_KEY or "local", timeout=TIMEOUT)
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    kw = dict(model=MODEL, temperature=0.0, max_tokens=max_tokens, messages=msgs)
    if _json_mode:
        try:
            r = _client.chat.completions.create(response_format={"type": "json_object"}, **kw)
            return r.choices[0].message.content or ""
        except BadRequestError:
            _json_mode = False       # e.g. LM Studio: plain text + parse_json instead
    r = _client.chat.completions.create(**kw)
    return r.choices[0].message.content or ""


def _claude(system: str, user: str) -> str:
    global _client
    import anthropic
    if _client is None:
        _client = anthropic.Anthropic(api_key=API_KEY or None, timeout=TIMEOUT)
    kw = dict(model=MODEL, max_tokens=16000, system=system,
              messages=[{"role": "user", "content": user}])
    if EFFORT:
        kw["output_config"] = {"effort": EFFORT}
    if os.environ.get("TEXTANON_ANTHROPIC_FALLBACKS", "1") == "1":
        # if the model declines a passage, the API retries it on a fallback model
        r = _client.beta.messages.create(betas=["server-side-fallback-2026-07-01"],
                                         fallbacks="default", **kw)
    else:
        r = _client.messages.create(**kw)
    if r.stop_reason == "refusal":
        return ""
    return "".join(b.text for b in r.content if b.type == "text")
