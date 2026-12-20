"""Typed schemas: MCP-compatible tool specs and routing results."""
from __future__ import annotations

import json
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ToolSpec:
    """One MCP tool: name, description, JSON-Schema input, plus routing metadata."""

    name: str
    description: str
    input_schema: dict
    domain: str = "general"
    tags: tuple[str, ...] = ()
    examples: tuple[str, ...] = ()

    def to_mcp_tool(self) -> dict:
        """The exact shape an MCP server returns from tools/list."""
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }

    @classmethod
    def from_mcp_tool(cls, tool: dict, domain: str = "general",
                      tags: tuple[str, ...] = ()) -> "ToolSpec":
        """Build from an MCP tools/list entry (or a plain dict like it)."""
        if not isinstance(tool, dict) or not tool.get("name"):
            raise ValueError("MCP tool must be a dict with a non-empty 'name'")
        schema = tool.get("inputSchema") or tool.get("input_schema") or {
            "type": "object", "properties": {}}
        return cls(name=str(tool["name"]),
                   description=str(tool.get("description", "")),
                   input_schema=schema, domain=domain, tags=tuple(tags))

    @property
    def index_text(self) -> str:
        """Text indexed for retrieval: name, domain, description, tags, args."""
        props = " ".join((self.input_schema.get("properties") or {}).keys())
        return (f"{self.name.replace('_', ' ')} {self.domain} {self.description} "
                f"{' '.join(self.tags)} {props} {' '.join(self.examples)}")

    def schema_tokens(self) -> int:
        """Estimated prompt tokens for this schema (chars/4, same for all arms)."""
        return max(1, len(json.dumps(self.to_mcp_tool())) // 4)


@dataclass
class ScoredTool:
    tool: ToolSpec
    score: float
    lexical_rank: int | None = None
    semantic_rank: int | None = None


@dataclass
class RouteResult:
    request: str
    strategy: str
    bound: list[ScoredTool]           # tools dynamically bound for the model
    total_registered: int
    ambiguous: bool = False
    expanded: bool = False            # ambiguity fallback widened the set
    cache_hit: bool = False
    latency_ms: float = 0.0
    stages: dict = field(default_factory=dict)  # per-stage rankings for UI/audit

    @property
    def bound_names(self) -> list[str]:
        return [s.tool.name for s in self.bound]

    @property
    def schema_tokens(self) -> int:
        return sum(s.tool.schema_tokens() for s in self.bound)

    def bound_mcp_tools(self) -> list[dict]:
        return [s.tool.to_mcp_tool() for s in self.bound]


@dataclass
class ToolCall:
    tool: str
    arguments: dict
    valid: bool
    errors: list[str] = field(default_factory=list)
    raw: str = ""
    prompt_tokens: int | None = None   # real usageMetadata when live
    latency_ms: float = 0.0
