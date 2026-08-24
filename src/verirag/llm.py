from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Protocol

from verirag.models import CheckFinding


class LLMClient(Protocol):
    def complete(self, prompt: str) -> str: ...


class MockLLMClient:
    """Deterministic stand-in used when no API key is configured."""

    def complete(self, prompt: str) -> str:
        return json.dumps(
            {
                "notes": [
                    "Mock LLM: no API key. Deterministic Veritable checks are the source of the verdict."
                ]
            }
        )


class OpenAICompatClient:
    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def complete(self, prompt: str) -> str:
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
            }
        ).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read().decode())
        return body["choices"][0]["message"]["content"]


def resolve_client(use_llm: bool, client: LLMClient | None = None) -> LLMClient | None:
    if client is not None:
        return client
    if not use_llm:
        return None
    key = os.environ.get("VERIRAG_OPENAI_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        return MockLLMClient()
    base = os.environ.get("VERIRAG_OPENAI_BASE_URL", "https://api.openai.com/v1")
    model = os.environ.get("VERIRAG_OPENAI_MODEL", "gpt-4o-mini")
    return OpenAICompatClient(key, base, model)


def optional_notes(client: LLMClient | None, summary: str, source: str, findings: list[CheckFinding]) -> list[str]:
    if client is None:
        return []
    prompt = (
        "You assist a methodological audit. Do not invent numbers. "
        "Given the summary, source extract, and check findings JSON, "
        "return JSON {\"notes\": [string, ...]} with at most 3 short notes.\n"
        f"SUMMARY:\n{summary[:4000]}\nSOURCE:\n{source[:6000]}\n"
        f"FINDINGS:\n{json.dumps([f.model_dump() for f in findings])[:6000]}"
    )
    try:
        raw = client.complete(prompt)
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError, OSError) as exc:
        return [f"LLM hook failed ({type(exc).__name__}); deterministic trail unchanged."]
    try:
        parsed = json.loads(raw)
        notes = parsed.get("notes", [])
        if isinstance(notes, list):
            return [str(n) for n in notes][:5]
    except json.JSONDecodeError:
        return [raw[:500]]
    return []
