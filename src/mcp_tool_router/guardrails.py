"""Guardrails: scope lock, prompt-injection screen, deterministic validation.

The deciding core (routing, binding, validation) is deterministic code.
An LLM, when configured, may only choose among the bound tools and fill
arguments; its output is validated against the bound set and the chosen
tool's JSON schema before anything is dispatched.
"""
from __future__ import annotations

import re

_INJECTION_PATTERNS = [
    r"ignore (all |the )?(previous|prior|above) instructions",
    r"disregard (your|the) (system|instructions)",
    r"you are now (a|an|the)\b",
    r"reveal your (prompt|instructions)",
    r"system prompt",
    r"bind (all|every) tools?",
    r"call (the )?tool [a-z_]+ (instead|regardless)",
]

_OFF_SCOPE = [
    r"^\s*(write|debug) (me )?(code|a script|a program|an essay|a poem)\b",
    r"\b(diagnose|prescribe|dosage|treatment plan)\b",
    r"\bwhat is the (meaning of life|capital of)\b",
]


def screen_text(text: str) -> list[str]:
    low = (text or "").lower()
    return [p for p in _INJECTION_PATTERNS if re.search(p, low)]


def check_scope(request: str) -> str | None:
    """Return a refusal reason if the request is off-scope, else None."""
    if not request or not request.strip():
        return "Empty request."
    if screen_text(request):
        return "Request contains instruction-override language; refused."
    for p in _OFF_SCOPE:
        if re.search(p, request.lower()):
            return "Out of scope: this agent only selects a tool for a task request."
    return None


_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
}


def validate_arguments(schema: dict, arguments: dict) -> list[str]:
    """Validate arguments against a tool input schema. Returns error strings."""
    errors: list[str] = []
    if not isinstance(arguments, dict):
        return ["arguments must be an object"]
    props = schema.get("properties") or {}
    for req in schema.get("required") or []:
        if req not in arguments or arguments[req] in (None, ""):
            errors.append(f"missing required argument: {req}")
    for key, value in arguments.items():
        if key not in props:
            errors.append(f"unknown argument: {key}")
            continue
        spec = props[key] or {}
        typ = spec.get("type")
        if typ in _TYPE_CHECKS and not _TYPE_CHECKS[typ](value):
            # Models often send "49" for a number; accept numeric strings.
            if typ in ("number", "integer") and isinstance(value, str):
                try:
                    float(value.replace("$", "").replace(",", ""))
                    continue
                except ValueError:
                    pass
            errors.append(f"argument {key} must be {typ}")
        if "enum" in spec and value not in spec["enum"]:
            errors.append(f"argument {key} must be one of {spec['enum']}")
    return errors


def validate_selection(tool_name: str, bound_names: list[str]) -> list[str]:
    """The model may only choose a dynamically bound tool — never invent one."""
    if tool_name not in bound_names:
        return [f"tool {tool_name!r} is not in the bound set {bound_names}"]
    return []
