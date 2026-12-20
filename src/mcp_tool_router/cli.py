"""CLI: route a request, run the benchmark, or serve the UI."""
from __future__ import annotations

import argparse
import json

from .catalog import demo_tools
from .prompts import ROUTER_SYSTEM_PROMPT
from .registry import ToolRegistry
from .router import STRATEGIES, ToolRouter


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="mcp-tool-router")
    sub = parser.add_subparsers(dest="cmd", required=True)
    route_p = sub.add_parser("route", help="route one request and show the bound set")
    route_p.add_argument("request")
    route_p.add_argument("--strategy", choices=STRATEGIES, default="hybrid")
    route_p.add_argument("--select", action="store_true",
                         help="also ask the live model to pick a tool (needs a key)")
    bench_p = sub.add_parser("benchmark", help="100 tools x 60 requests, four strategies")
    bench_p.add_argument("--offline", action="store_true",
                         help="retrieval-only numbers, no live selection")
    sub.add_parser("ui", help="serve the animated narrowing UI")
    sub.add_parser("prompt", help="print the selection system prompt")
    args = parser.parse_args(argv)

    if args.cmd == "prompt":
        print(ROUTER_SYSTEM_PROMPT)
        return 0
    if args.cmd == "ui":
        from .ui import serve
        serve()
        return 0
    if args.cmd == "benchmark":
        from .benchmark import format_table, run_benchmark
        result = run_benchmark(live=not args.offline)
        print(format_table(result))
        print(f"\nsemantic_mode={result['semantic_mode']} "
              f"model={result['selection_model']}")
        with open("benchmarks/results.json", "w") as fh:
            json.dump(result, fh, indent=1)
        print("wrote benchmarks/results.json")
        return 0

    registry = ToolRegistry(demo_tools())
    router = ToolRouter(registry)
    route = router.route(args.request, strategy=args.strategy)
    print(f"semantic index: {router.semantic_mode}")
    print(f"{route.total_registered} registered -> {len(route.bound)} bound "
          f"({route.schema_tokens} schema tokens vs "
          f"{registry.total_schema_tokens()} for all, "
          f"{route.latency_ms:.1f} ms, ambiguous={route.ambiguous}, "
          f"expanded={route.expanded})")
    for scored in route.bound:
        print(f"  {scored.score:.5f}  {scored.tool.name} — {scored.tool.description}")
    if args.select:
        from .llm import GeminiSelector
        call = GeminiSelector().select(route)
        print(f"\nlive model chose: {call.tool} {json.dumps(call.arguments)}")
        print(f"valid={call.valid} errors={call.errors} "
              f"prompt_tokens={call.prompt_tokens} latency={call.latency_ms:.0f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
