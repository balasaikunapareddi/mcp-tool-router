"""ToolRoutingAgent: guardrails -> route -> bind -> live select -> validate.

Dispatch is yours: register a handler per tool (e.g. an MCP client call)
or take the validated ToolCall and send it through your own MCP client.
The agent never executes a tool the model invented or arguments that fail
the tool's schema.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .guardrails import check_scope
from .llm import GeminiSelector
from .registry import ToolRegistry
from .router import ToolRouter
from .schemas import RouteResult, ToolCall


@dataclass
class AgentResult:
    request: str
    route: RouteResult | None
    call: ToolCall | None
    refused: str | None = None
    output: object = None


class ToolRoutingAgent:
    def __init__(self, registry: ToolRegistry, router: ToolRouter | None = None,
                 selector: GeminiSelector | None = None,
                 handlers: dict[str, Callable[[dict], object]] | None = None):
        self.registry = registry
        self.router = router or ToolRouter(registry)
        self.selector = selector or GeminiSelector()
        self.handlers = handlers or {}

    def handle(self, request: str, strategy: str = "hybrid") -> AgentResult:
        refusal = check_scope(request)
        if refusal:
            return AgentResult(request=request, route=None, call=None, refused=refusal)
        route = self.router.route(request, strategy=strategy)
        call = self.selector.select(route)  # live model; raises without a key
        output = None
        if call.valid and call.tool in self.handlers:
            output = self.handlers[call.tool](call.arguments)
        return AgentResult(request=request, route=route, call=call, output=output)
