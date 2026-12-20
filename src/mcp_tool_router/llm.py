"""Live model selection: the LLM picks ONE tool from the bound set.

Provider: Google Gemini REST (stdlib only). Model from MCP_ROUTER_MODEL,
default gemini-3.5-flash-lite. Key from GEMINI_API_KEY / GOOGLE_API_KEY.
There is no fake/stub model: without a key, selection raises and callers
must say so. Deterministic routing (retrieval + binding) works offline.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

from .guardrails import validate_arguments, validate_selection
from .prompts import ROUTER_SYSTEM_PROMPT, SELECTION_USER_TEMPLATE
from .schemas import RouteResult, ToolCall


class GeminiSelector:
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        self.model = model or os.environ.get("MCP_ROUTER_MODEL", "gemini-3.5-flash-lite")
        self.calls = 0

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def select(self, route: RouteResult, retries: int = 7) -> ToolCall:
        if not self.available:
            raise RuntimeError(
                "no GEMINI_API_KEY configured; live selection unavailable "
                "(routing/binding still work offline)")
        user = SELECTION_USER_TEMPLATE.format(
            request=route.request, count=len(route.bound),
            total=route.total_registered,
            tools_json=json.dumps(route.bound_mcp_tools(), indent=1))
        payload = {
            "systemInstruction": {"parts": [{"text": ROUTER_SYSTEM_PROMPT}]},
            "contents": [{"parts": [{"text": user}]}],
            "generationConfig": {"responseMimeType": "application/json",
                                 "temperature": 0},
        }
        last_err: Exception | None = None
        for attempt in range(retries):
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{self.model}:generateContent",
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json",
                         "x-goog-api-key": self.api_key})
            start = time.time()
            try:
                self.calls += 1
                with urllib.request.urlopen(req, timeout=120) as resp:
                    out = json.load(resp)
            except urllib.error.HTTPError as exc:
                last_err = exc
                body = exc.read().decode(errors="replace")
                transient = exc.code in (429, 500, 503) or body.lstrip().startswith("<")
                if transient and attempt < retries - 1:
                    time.sleep(min(90, 15 * (attempt + 1)))
                    continue
                raise RuntimeError(f"Gemini HTTP {exc.code}: {body[:2000]}") from exc
            except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
                last_err = exc
                if attempt < retries - 1:
                    time.sleep(min(90, 15 * (attempt + 1)))
                    continue
                raise
            latency = (time.time() - start) * 1000
            text = out["candidates"][0]["content"]["parts"][0]["text"]
            usage = (out.get("usageMetadata") or {}).get("promptTokenCount")
            try:
                parsed = json.loads(text)
                tool = str(parsed.get("tool", ""))
                arguments = parsed.get("arguments") or {}
            except (ValueError, AttributeError):
                return ToolCall(tool="", arguments={}, valid=False,
                                errors=["model did not return valid JSON"],
                                raw=text, prompt_tokens=usage, latency_ms=latency)
            errors = validate_selection(tool, route.bound_names)
            if not errors:
                spec = next(s.tool for s in route.bound if s.tool.name == tool)
                errors += validate_arguments(spec.input_schema, arguments)
            return ToolCall(tool=tool, arguments=arguments, valid=not errors,
                            errors=errors, raw=text, prompt_tokens=usage,
                            latency_ms=latency)
        raise RuntimeError(f"live selection failed after retries: {last_err}")
