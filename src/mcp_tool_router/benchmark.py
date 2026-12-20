"""Fair benchmark: 100 tools, 60 labelled requests, four binding strategies.

Every arm gets the same requests, the same selection prompt, the same live
model at temperature 0, and the same argument-checking rule. Only the
bound tool set differs:

  all_tools  all 100 schemas bound (the baseline)
  static     one whole domain bound (keyword-centroid domain pick)
  semantic   semantic top-5 bound
  hybrid     lexical+semantic RRF top-5, expanding to top-10 when ambiguous

Metrics per arm: correct tool selection, correct arguments (expected
substrings present in flattened argument values, case/comma-insensitive),
gold-tool recall in the bound set, mean bound size, mean schema tokens
(estimated chars/4, same estimator for all arms), mean real prompt tokens
from the API usage metadata, mean routing latency and mean total latency.

Retrieval-only mode (no key) reports recall/tokens/routing latency and
labels selection as not measured — it never fabricates model numbers.
"""
from __future__ import annotations

import json
import re
import hashlib
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

from .catalog import REQUESTS, demo_tools
from .llm import GeminiSelector
from .registry import ToolRegistry
from .router import STRATEGIES, ToolRouter


def _norm(text: str) -> str:
    return re.sub(r"[$,\s]+", " ", str(text).lower()).strip()


def args_correct(arguments: dict, expected: list[str]) -> bool:
    flat = _norm(json.dumps(arguments))
    compact = flat.replace(" ", "")
    return all(_norm(e).replace(" ", "") in compact for e in expected)


def run_benchmark(live: bool = True, limit: int | None = None,
                  workers: int = 1, strategies: tuple = STRATEGIES,
                  pace_s: float = 0.0) -> dict:
    """pace_s: sleep between live selection calls (free-tier rate limits).
    Live selections are cached in benchmarks/.selection-cache.json keyed by
    (strategy, request, bound set, model) so an interrupted benchmark can
    resume without re-spending quota; cached rows keep their original
    measured latency and prompt-token counts."""
    registry = ToolRegistry(demo_tools())
    router = ToolRouter(registry)
    selector = GeminiSelector()
    requests = REQUESTS[:limit] if limit else REQUESTS
    if live and not selector.available:
        raise RuntimeError("live benchmark needs GEMINI_API_KEY; "
                           "use live=False for retrieval-only numbers")

    router.prewarm_queries([r[0] for r in requests])
    arms: dict[str, dict] = {}
    detail: list[dict] = []
    for strategy in strategies:
        rows = []
        # Routing first (sequential, deterministic; query embeddings cached
        # and shared across arms, as they would be behind one index).
        routes = [router.route(req, strategy=strategy, use_cache=False)
                  for req, _gold, _exp in requests]
        calls = [None] * len(requests)
        if live:
            cache_path = "benchmarks/.selection-cache.json"
            cache = {}
            if os.path.exists(cache_path):
                try:
                    cache = json.load(open(cache_path))
                except (ValueError, OSError):
                    cache = {}
            from .schemas import ToolCall
            def select_cached(route):
                key = hashlib.sha256(json.dumps(
                    [strategy, route.request, route.bound_names,
                     selector.model]).encode()).hexdigest()
                if key in cache:
                    return ToolCall(**cache[key])
                call = selector.select(route)
                cache[key] = {"tool": call.tool, "arguments": call.arguments,
                              "valid": call.valid, "errors": call.errors,
                              "raw": call.raw,
                              "prompt_tokens": call.prompt_tokens,
                              "latency_ms": call.latency_ms}
                os.makedirs("benchmarks", exist_ok=True)
                with open(cache_path, "w") as fh:
                    json.dump(cache, fh)
                if pace_s:
                    time.sleep(pace_s)
                return call
            if workers > 1:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    calls = list(pool.map(select_cached, routes))
            else:
                calls = [select_cached(r) for r in routes]
        for (req, gold, expected), route, call in zip(requests, routes, calls):
            row = {
                "strategy": strategy, "request": req, "gold": gold,
                "bound_size": len(route.bound),
                "recall": gold in route.bound_names,
                "schema_tokens": route.schema_tokens,
                "routing_ms": round(route.latency_ms, 2),
                "expanded": route.expanded,
                "selected": call.tool if call else None,
                "correct_tool": (call.tool == gold) if call else None,
                # Correct args only counts with the correct tool: right
                # substrings in a wrong tool's arguments are not a success.
                "correct_args": ((call.tool == gold
                                  and args_correct(call.arguments, expected))
                                 if call else None),
                "valid_call": call.valid if call else None,
                "prompt_tokens": call.prompt_tokens if call else None,
                "selection_ms": round(call.latency_ms, 1) if call else None,
                "arguments": call.arguments if call else None,
            }
            rows.append(row)
            detail.append(row)
        n = len(rows)
        def mean(key):
            vals = [r[key] for r in rows if r[key] is not None]
            return round(statistics.mean(vals), 2) if vals else None
        arms[strategy] = {
            "requests": n,
            "correct_selection": (sum(r["correct_tool"] for r in rows)
                                  if live else None),
            "correct_args": (sum(r["correct_args"] for r in rows)
                             if live else None),
            "gold_recall": sum(r["recall"] for r in rows),
            "mean_bound_size": mean("bound_size"),
            "mean_schema_tokens": mean("schema_tokens"),
            "mean_prompt_tokens": mean("prompt_tokens"),
            "mean_routing_ms": mean("routing_ms"),
            "mean_selection_ms": mean("selection_ms"),
            "mean_total_ms": (round(mean("routing_ms") + mean("selection_ms"), 1)
                              if live else mean("routing_ms")),
            "expansions": sum(r["expanded"] for r in rows),
        }
        # Checkpoint after each arm so a rate-limit failure loses nothing.
        try:
            os.makedirs("benchmarks", exist_ok=True)
            with open("benchmarks/results.partial.json", "w") as fh:
                json.dump({"arms": arms, "detail": detail}, fh, indent=1)
        except OSError:
            pass
    return {
        "tools": len(registry), "requests": len(requests),
        "semantic_mode": router.semantic_mode,
        "selection_model": selector.model if live else None,
        "live": live, "arms": arms, "detail": detail,
    }


def format_table(result: dict) -> str:
    n = result["requests"]
    lines = [f"| Strategy | Correct tool | Correct args | Gold recall | "
             f"Mean bound | Schema tokens | Prompt tokens (API) | Mean total latency |",
             "|---|---|---|---|---|---|---|---|"]
    labels = {"all_tools": "All 100 tools bound", "static": "Static domain (10)",
              "semantic": "Semantic top-5", "hybrid": "Hybrid + fallback"}
    for name, arm in result["arms"].items():
        def frac(v):
            return f"{v}/{n}" if v is not None else "not measured"
        lines.append(
            f"| {labels.get(name, name)} | {frac(arm['correct_selection'])} | "
            f"{frac(arm['correct_args'])} | {arm['gold_recall']}/{n} | "
            f"{arm['mean_bound_size']} | {arm['mean_schema_tokens']} | "
            f"{arm['mean_prompt_tokens'] or '—'} | {arm['mean_total_ms']} ms |")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    live = "--offline" not in sys.argv
    start = time.time()
    result = run_benchmark(live=live)
    print(format_table(result))
    print(f"\nsemantic_mode={result['semantic_mode']} "
          f"model={result['selection_model']} wall={time.time()-start:.1f}s")
    with open("benchmarks/results.json", "w") as fh:
        json.dump(result, fh, indent=1)
    print("wrote benchmarks/results.json")
