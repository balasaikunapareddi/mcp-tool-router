#!/usr/bin/env python3
"""Demo: prompt, routing stages, cache, and (optionally) live selection/benchmark.

  python3 examples/demo.py              # offline routing walkthrough
  python3 examples/demo.py live         # + live model selection (needs GEMINI_API_KEY)
  python3 examples/demo.py benchmark    # 100 tools x 60 requests, four strategies (live)
  python3 examples/demo.py benchmark --offline
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mcp_tool_router import ToolRegistry, ToolRouter, demo_tools
from mcp_tool_router.prompts import ROUTER_SYSTEM_PROMPT

REQUESTS = [
    "Refund $49 to customer C-102 for the duplicate charge",
    "Void today's $200 authorization before it settles",
    "Are we about to breach the SLA on ticket T-902?",
    "Draft a reply to the vendor but do not send it yet",
]


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] == "benchmark":
        from mcp_tool_router.benchmark import format_table, run_benchmark
        result = run_benchmark(live="--offline" not in args,
                               pace_s=float(__import__("os").environ.get("MCP_ROUTER_BENCH_PACE_S", "0")))
        print(format_table(result))
        print(f"\nsemantic_mode={result['semantic_mode']} model={result['selection_model']}")
        Path("benchmarks").mkdir(exist_ok=True)
        Path("benchmarks/results.json").write_text(json.dumps(result, indent=1))
        print("wrote benchmarks/results.json")
        return 0

    print("=== System prompt (prompts.py) ===\n" + ROUTER_SYSTEM_PROMPT)
    registry = ToolRegistry(demo_tools())
    router = ToolRouter(registry)
    print(f"=== {len(registry)} tools, {registry.total_schema_tokens()} schema tokens "
          f"if all bound; semantic index: {router.semantic_mode} ===\n")
    for request in REQUESTS:
        route = router.route(request)
        print(f"{request!r}\n  -> bound {len(route.bound)}/{route.total_registered} "
              f"({route.schema_tokens} tokens, {route.latency_ms:.1f} ms, "
              f"ambiguous={route.ambiguous}, expanded={route.expanded})")
        for scored in route.bound:
            print(f"     {scored.tool.name}")
        again = router.route(request)
        print(f"  cache hit: {again.cache_hit} in {again.latency_ms:.3f} ms")
        if args and args[0] == "live":
            from mcp_tool_router.llm import GeminiSelector
            call = GeminiSelector().select(route)
            print(f"  live model chose: {call.tool} {json.dumps(call.arguments)} "
                  f"valid={call.valid} prompt_tokens={call.prompt_tokens}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
