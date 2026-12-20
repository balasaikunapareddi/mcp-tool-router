"""Tool registry: register MCP tools, index their schemas, look them up."""
from __future__ import annotations

from .schemas import ToolSpec


class ToolRegistry:
    """Holds every tool an MCP server (or several) exposes.

    Register tools once at startup; the router indexes them and binds only
    a small subset per request, so the model never sees all 100 schemas.
    """

    def __init__(self, tools: list[ToolSpec] | None = None):
        self._tools: dict[str, ToolSpec] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: ToolSpec) -> None:
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool name: {tool.name}")
        if not tool.description.strip():
            raise ValueError(f"tool {tool.name} needs a description to be routable")
        self._tools[tool.name] = tool

    def register_mcp_tools(self, mcp_tools: list[dict], domain: str = "general") -> int:
        """Register a raw MCP tools/list payload. Returns count added."""
        for entry in mcp_tools:
            self.register(ToolSpec.from_mcp_tool(entry, domain=domain))
        return len(mcp_tools)

    def get(self, name: str) -> ToolSpec:
        return self._tools[name]

    def all(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools)

    def domains(self) -> dict[str, list[ToolSpec]]:
        out: dict[str, list[ToolSpec]] = {}
        for tool in self._tools.values():
            out.setdefault(tool.domain, []).append(tool)
        return out

    def by_domain(self, domain: str) -> list[ToolSpec]:
        return self.domains().get(domain, [])

    def total_schema_tokens(self) -> int:
        return sum(t.schema_tokens() for t in self._tools.values())

    def __len__(self) -> int:
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        return name in self._tools
