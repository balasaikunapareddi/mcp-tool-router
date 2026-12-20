#!/usr/bin/env python3
"""Build your app on the router: register YOUR MCP tools, route, dispatch.

Works offline for routing. Set GEMINI_API_KEY to also run live selection
(real model, nothing mocked); without a key it stops after binding and
says so.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mcp_tool_router import ToolRegistry, ToolRouter

# Exactly the shape an MCP server returns from tools/list.
MY_MCP_TOOLS = [
    {"name": "weather_forecast", "description": "Get the weather forecast for a city.",
     "inputSchema": {"type": "object",
                     "properties": {"city": {"type": "string", "description": "City name"}},
                     "required": ["city"]}},
    {"name": "book_taxi", "description": "Book a taxi ride between two places.",
     "inputSchema": {"type": "object",
                     "properties": {"from_place": {"type": "string"},
                                    "to_place": {"type": "string"}},
                     "required": ["from_place", "to_place"]}},
    {"name": "order_food", "description": "Order food delivery from a restaurant.",
     "inputSchema": {"type": "object",
                     "properties": {"restaurant": {"type": "string"},
                                    "items": {"type": "array"}},
                     "required": ["restaurant", "items"]}},
]


def main() -> int:
    registry = ToolRegistry()
    registry.register_mcp_tools(MY_MCP_TOOLS, domain="mine")
    router = ToolRouter(registry)
    request = "Will it rain in Minneapolis tomorrow?"
    route = router.route(request)
    print(f"{request!r} -> bound {route.bound_names} "
          f"({route.schema_tokens} schema tokens)")
    if not (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")):
        print("No GEMINI_API_KEY set: stopping after binding. "
              "Set a key for live model selection.")
        return 0
    from mcp_tool_router import GeminiSelector
    call = GeminiSelector().select(route)
    print(f"live model chose {call.tool} {call.arguments} valid={call.valid}")
    # Dispatch call.tool / call.arguments through your MCP client here.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
