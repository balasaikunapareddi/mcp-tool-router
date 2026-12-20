"""ToolRouter: registry -> schema indexing -> retrieval -> dynamic binding.

Strategies (the four benchmark arms, same code paths in production use):
  all_tools   bind every registered schema (the baseline that breaks)
  static      bind one whole domain, chosen by keyword centroid (static
              per-domain toolsets, as many apps hard-code today)
  semantic    bind semantic top-k only
  hybrid      lexical + semantic RRF top-k, with ambiguity fallback:
              when the top candidates are too close (or all weak), expand
              the bound set instead of guessing — still far smaller than 100.

Route results are cached by (strategy, normalized request); a cache hit
returns in microseconds and is labelled as such.
"""
from __future__ import annotations

import time
from collections import OrderedDict

from .registry import ToolRegistry
from .retrieval import GeminiEmbedder, SemanticIndex, TfidfIndex, reciprocal_rank_fusion, tokenize
from .schemas import RouteResult, ScoredTool, ToolSpec

STRATEGIES = ("all_tools", "static", "semantic", "hybrid")


class ToolRouter:
    def __init__(self, registry: ToolRegistry, k: int = 5,
                 embedder: GeminiEmbedder | None = None,
                 expand_k: int = 10, margin_threshold: float = 0.02,
                 cache_size: int = 512):
        self.registry = registry
        self.k = k
        self.expand_k = expand_k
        self.margin_threshold = margin_threshold
        self.cache_size = cache_size
        self._cache: OrderedDict[tuple[str, str], RouteResult] = OrderedDict()
        tools = registry.all()
        self.lexical = TfidfIndex(tools)
        self.semantic = SemanticIndex(tools, embedder=embedder)
        # Domain centroids for the static-domain arm: TF-IDF cosine against
        # each domain's concatenated tool text (a keyword domain classifier,
        # as apps that hard-code per-domain toolsets effectively rely on).
        self._domain_docs = [
            ToolSpec(name=domain, description=" ".join(t.index_text for t in members),
                     input_schema={"type": "object", "properties": {}}, domain=domain)
            for domain, members in registry.domains().items()]
        self._domain_index = TfidfIndex(self._domain_docs)

    @property
    def semantic_mode(self) -> str:
        return self.semantic.mode

    # -- strategy implementations -----------------------------------------
    def _static_domain(self, request: str) -> str:
        return self._domain_index.search(request, k=1)[0][0].name

    def prewarm_queries(self, queries: list[str]) -> None:
        """Batch-embed queries up front (one call per 50, not one per query)."""
        if self.semantic._vectors is not None:
            self.semantic.embedder.embed(queries, task_type="RETRIEVAL_QUERY")

    def route(self, request: str, strategy: str = "hybrid",
              use_cache: bool = True) -> RouteResult:
        if strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy {strategy!r}; choose from {STRATEGIES}")
        key = (strategy, " ".join(request.lower().split()))
        start = time.perf_counter()
        if use_cache and key in self._cache:
            hit = self._cache[key]
            self._cache.move_to_end(key)
            return RouteResult(request=request, strategy=strategy, bound=hit.bound,
                               total_registered=hit.total_registered,
                               ambiguous=hit.ambiguous, expanded=hit.expanded,
                               cache_hit=True,
                               latency_ms=(time.perf_counter() - start) * 1000,
                               stages=hit.stages)

        total = len(self.registry)
        stages: dict = {}
        ambiguous = expanded = False

        if strategy == "all_tools":
            bound = [ScoredTool(t, 0.0) for t in self.registry.all()]
        elif strategy == "static":
            domain = self._static_domain(request)
            stages["domain"] = domain
            bound = [ScoredTool(t, 0.0) for t in self.registry.by_domain(domain)]
        elif strategy == "semantic":
            ranking = self.semantic.search(request)
            stages["semantic"] = [(t.name, round(s, 4)) for t, s in ranking[:15]]
            bound = [ScoredTool(t, s, semantic_rank=i + 1)
                     for i, (t, s) in enumerate(ranking[:self.k])]
        else:  # hybrid + ambiguity fallback expansion
            lexical = self.lexical.search(request)
            semantic = self.semantic.search(request)
            stages["lexical"] = [(t.name, round(s, 4)) for t, s in lexical[:15]]
            stages["semantic"] = [(t.name, round(s, 4)) for t, s in semantic[:15]]
            fused = reciprocal_rank_fusion([lexical, semantic], weights=[1.0, 1.2])
            stages["fused"] = [(t.name, round(s, 5)) for t, s in fused[:15]]
            lex_rank = {t.name: i + 1 for i, (t, _) in enumerate(lexical)}
            sem_rank = {t.name: i + 1 for i, (t, _) in enumerate(semantic)}
            # Ambiguity: top-2 fused scores within margin, or the two
            # retrievers disagree on #1, or the best semantic score is weak.
            top, second = fused[0][1], fused[1][1] if len(fused) > 1 else 0.0
            margin = (top - second) / top if top else 0.0
            disagree = lexical[0][0].name != semantic[0][0].name
            weak = semantic[0][1] < 0.35 and lexical[0][1] < 0.25
            ambiguous = margin < self.margin_threshold or (disagree and margin < 0.04) or weak
            stages["margin"] = round(margin, 4)
            stages["retrievers_disagree"] = disagree
            limit = self.expand_k if ambiguous else self.k
            expanded = ambiguous
            bound = [ScoredTool(t, s, lexical_rank=lex_rank[t.name],
                                semantic_rank=sem_rank[t.name])
                     for t, s in fused[:limit]]

        result = RouteResult(request=request, strategy=strategy, bound=bound,
                             total_registered=total, ambiguous=ambiguous,
                             expanded=expanded, cache_hit=False,
                             latency_ms=(time.perf_counter() - start) * 1000,
                             stages=stages)
        if use_cache:
            self._cache[key] = result
            while len(self._cache) > self.cache_size:
                self._cache.popitem(last=False)
        return result

    def clear_cache(self) -> None:
        self._cache.clear()
