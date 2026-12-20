"""mcp-tool-router: routing middleware so an AI with 100 MCP tools picks the right one."""
from .agent import AgentResult, ToolRoutingAgent
from .catalog import REQUESTS, demo_tools
from .llm import GeminiSelector
from .registry import ToolRegistry
from .router import STRATEGIES, ToolRouter
from .schemas import RouteResult, ScoredTool, ToolCall, ToolSpec

__version__ = "0.1.0"
__all__ = ["AgentResult", "ToolRoutingAgent", "REQUESTS", "demo_tools",
           "GeminiSelector", "ToolRegistry", "STRATEGIES", "ToolRouter",
           "RouteResult", "ScoredTool", "ToolCall", "ToolSpec", "__version__"]
